"""Pull plans: lists of requests (jobs). A plan only describes calls; pull.py makes them.

    world      D1/D2: every reporter, partner = World, 2012-2025, classic            (56 calls)
    bilateral  D1/D2: every reporter, all partners, 2023, classic                    (4 calls)
    audit      D6: plus = full breakdown (the API value is plus, amended), all reporters, not in the fact table (9 calls)

One call per (hs level, flow, year). HS4 uses the two headings, HS6 uses the union of both vintages (D3).
"""

from __future__ import annotations

from dataclasses import dataclass

from .allowlist import HS4_CODES, HS6_CODES, MAX_RECORDS, chunk_periods

YEARS = list(range(2012, 2026))
FLOWS = ["X", "M"]
HS_LEVELS = {"hs4": sorted(HS4_CODES), "hs6": sorted(HS6_CODES)}

# D4 puts a single `period=` folder in the path, so each call covers one year. chunk_periods (D9) still enforces
# the 12-period ceiling; raising this number would need a multi-year path label, and the 100k-record cap would bite.
PERIODS_PER_CALL = 1


@dataclass(frozen=True)
class Job:
    """One planned API call."""
    mode: str                      # classic | plus  (breakdownMode, D6; plus = full breakdown)
    level: str                     # world | bilateral
    hs: str                        # hs4 | hs6
    flow: str                      # X | M
    periods: tuple[int, ...]
    reporters: tuple[int, ...] = ()   # empty = all reporters (D2). Filled only by splits and the canary.
    purpose: str = "plan"          # plan | canary

    def params(self) -> dict:
        """The query parameters sent to the API (no key)."""
        params = {
            "period": ",".join(str(p) for p in self.periods),
            "cmdCode": ",".join(HS_LEVELS[self.hs]),
            "flowCode": self.flow,
            "breakdownMode": self.mode,
            "maxRecords": MAX_RECORDS,
        }
        if self.level == "world":
            params["partnerCode"] = 0          # bilateral omits partnerCode: all partners (D5: includes World rows)
        if self.reporters:
            params["reporterCode"] = ",".join(str(r) for r in self.reporters)
        return params


def _jobs(mode: str, level: str, years: list[int], flows: list[str], hs_levels: list[str]) -> list[Job]:
    return [
        Job(mode, level, hs, flow, tuple(period_chunk))
        for hs in hs_levels
        for flow in flows
        for period_chunk in chunk_periods(years, PERIODS_PER_CALL)
    ]


def world_plan() -> list[Job]:
    return _jobs("classic", "world", YEARS, FLOWS, ["hs4", "hs6"])


def bilateral_plan() -> list[Job]:
    return _jobs("classic", "bilateral", [2023], FLOWS, ["hs4", "hs6"])


def audit_plan() -> list[Job]:
    """D6: plus = full breakdown (D6; the API value is plus, amended). World 2023 and 2015, both flows, HS4 and HS6, plus bilateral 2023 exports at HS4."""
    world = _jobs("plus", "world", [2015, 2023], FLOWS, ["hs4", "hs6"])
    bilateral = _jobs("plus", "bilateral", [2023], ["X"], ["hs4"])
    return world + bilateral


PLANS = {"world": world_plan, "bilateral": bilateral_plan, "audit": audit_plan}

ITALY = 380


def canary_job() -> Job:
    """D5.5: one known-good call per run (Italy 2023, HS 1509, exports, World) that must return rows.

    Uses the HS4 code list like any hs4 call; Italy 2023 exports is known to have data (D3). Reporter split reuses
    the `reporters` field, so the canary shows up in the manifest as an ordinary single-reporter request.
    """
    return Job("classic", "world", "hs4", "X", (2023,), reporters=(ITALY,), purpose="canary")
