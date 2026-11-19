"""Pre-flight checks (D5) and response guards (D5.6, D6).

The Comtrade API silently drops invalid values inside a list and silently ignores unknown parameter names, so a
typo looks like "no data". The only defence is to check every request BEFORE it is sent. Anything outside the
lists below aborts the run before any call is made.

The lists are maintained by hand: a new legitimate HS code or parameter means editing this file (D5 consequences).
"""

from __future__ import annotations

# --- What a request may contain ------------------------------------------------------------------------------------

# Parameter names the extractor is allowed to send. Anything else is ignored by the API, so we refuse it here.
ALLOWED_PARAMS = {
    "reporterCode",   # only for the canary and for reporter splits (D2, D5.5)
    "partnerCode",    # only 0 (= World)
    "period",
    "cmdCode",
    "flowCode",
    "breakdownMode",  # D6
    "maxRecords",     # D5.2: explicit on every call, so we can detect truncation
}

FLOWS = {"X", "M"}                      # D7: re-exports (RX, RM) are skipped for now
PERIODS = set(range(2012, 2026))        # D1: 2012 to 2025
MAX_PERIODS_PER_REQUEST = 12            # D9: the API rejects longer period lists
BREAKDOWN_MODES = {"classic", "plus"}   # D6. plus = full breakdown (D6; the API value is plus, amended)
MAX_RECORDS = 100_000                   # API cap with a subscription key (D1)

# HS codes, per vintage (D3). Requests list the union, because each reporter reports in its own vintage and the
# API silently drops codes that do not exist in a given period. 150990 exists in both vintages.
HS4_CODES = {"1509", "1510"}
HS6_CODES_BEFORE_2022 = {"150910", "150990", "151000"}
HS6_CODES_FROM_2022 = {"150920", "150930", "150940", "150990", "151010", "151090"}
HS6_CODES = HS6_CODES_BEFORE_2022 | HS6_CODES_FROM_2022
ALLOWED_CMD_CODES = HS4_CODES | HS6_CODES


class AllowlistError(ValueError):
    """A request broke a pre-flight rule. The run must stop before calling the API."""


def split_list(value) -> list[str]:
    """'2012,2013' -> ['2012', '2013']. Accepts ints too."""
    return [part.strip() for part in str(value).split(",")]


def validate_request(params: dict, reporters: set[int] | None = None) -> None:
    """Check one request's parameters (D5.1). Raises AllowlistError on the first problem.

    `reporters` is the set of valid reporter codes from the reference list. If a request carries `reporterCode` and
    no set is given, the request is refused (dry-run passes None and skips the reporter check on purpose).
    """
    unknown = set(params) - ALLOWED_PARAMS
    if unknown:
        raise AllowlistError(f"unknown parameter name(s): {sorted(unknown)}")

    for required in ("period", "cmdCode", "flowCode", "breakdownMode", "maxRecords"):
        if required not in params:
            raise AllowlistError(f"missing parameter: {required}")

    bad_flows = [f for f in split_list(params["flowCode"]) if f not in FLOWS]
    if bad_flows:
        raise AllowlistError(f"flowCode not allowed: {bad_flows}")

    periods = split_list(params["period"])
    if len(periods) > MAX_PERIODS_PER_REQUEST:
        raise AllowlistError(f"{len(periods)} periods in one request, max is {MAX_PERIODS_PER_REQUEST} (D9)")
    bad_periods = [p for p in periods if not p.isdigit() or int(p) not in PERIODS]
    if bad_periods:
        raise AllowlistError(f"period not allowed: {bad_periods}")

    bad_codes = [c for c in split_list(params["cmdCode"]) if c not in ALLOWED_CMD_CODES]
    if bad_codes:
        raise AllowlistError(f"cmdCode not allowed: {bad_codes}")

    if params["breakdownMode"] not in BREAKDOWN_MODES:
        raise AllowlistError(f"breakdownMode not allowed: {params['breakdownMode']}")

    max_records = str(params["maxRecords"])
    if not max_records.isdigit() or not 0 < int(max_records) <= MAX_RECORDS:
        raise AllowlistError(f"maxRecords must be between 1 and {MAX_RECORDS}: {params['maxRecords']}")

    if "partnerCode" in params and str(params["partnerCode"]) != "0":
        raise AllowlistError(f"partnerCode other than 0 (World) is not allowed: {params['partnerCode']}")

    if "reporterCode" in params:
        if reporters is None:
            raise AllowlistError("reporterCode given but no reporter reference list to check it against")
        codes = split_list(params["reporterCode"])
        bad = [c for c in codes if not c.isdigit() or int(c) not in reporters]
        if bad:
            raise AllowlistError(f"reporterCode not in the reference list: {bad}")


def chunk_periods(periods: list[int], size: int = MAX_PERIODS_PER_REQUEST) -> list[list[int]]:
    """Cut a period list into pieces of at most `size` (D9). Never more than 12, whatever `size` says."""
    size = min(size, MAX_PERIODS_PER_REQUEST)
    return [periods[i:i + size] for i in range(0, len(periods), size)]


# --- Checks on what comes back ---------------------------------------------------------------------------------------

def rows_outside_request(params: dict, data: list[dict]) -> int:
    """D5.6: number of rows that do not match the filters we sent. A cheap extra, NOT a typo catcher.

    Compares only fields that are present in the row, so a missing column never counts as a mismatch.
    """
    wanted = {
        "period": {int(p) for p in split_list(params["period"])},
        "flowCode": set(split_list(params["flowCode"])),
        "cmdCode": set(split_list(params["cmdCode"])),
    }
    if "reporterCode" in params:
        wanted["reporterCode"] = {int(c) for c in split_list(params["reporterCode"])}
    if "partnerCode" in params:
        wanted["partnerCode"] = {int(params["partnerCode"])}

    bad = 0
    for row in data:
        for field, allowed in wanted.items():
            value = row.get(field)
            if value is None:
                continue
            value = int(value) if field in ("period", "reporterCode", "partnerCode") else str(value)
            if value not in allowed:
                bad += 1
                break
    return bad


def rows_not_clean_total(data: list[dict]) -> int:
    """D6: in classic mode every row must be the clean total (customsCode C00, motCode 0, partner2Code 0).

    A row counts as a violation if one of the three fields is missing OR has another value (review fix 4: a
    missing field no longer passes). Values are compared as text, so "0" and 0 are both fine.
    """
    expected = {"customsCode": "C00", "motCode": "0", "partner2Code": "0"}
    bad = 0
    for row in data:
        for field, wanted in expected.items():
            if field not in row or str(row[field]) != wanted:
                bad += 1
                break
    return bad
