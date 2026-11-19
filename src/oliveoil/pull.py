"""Run a pull plan: validate, call the API, land every response, write the manifest.

    uv run python -m oliveoil.pull world --dry-run     print the planned requests, call nothing
    uv run python -m oliveoil.pull world               run the plan (real API calls, needs the key in .env)
    uv run python -m oliveoil.pull reference           download the public reporter list (needed once)

Plans: world, bilateral, audit (see plans.py). Each run writes a new run=<timestamp> folder (D4).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import landing
from .allowlist import AllowlistError, rows_not_clean_total, rows_outside_request, validate_request
from .client import DATA_URL, ComtradeClient, FatalApiError, parse_reporters
from .plans import PLANS, Job, canary_job

DAILY_CALL_BUDGET = 500          # Comtrade free key (D4); a run that plans more than this is refused
ENDPOINT = DATA_URL.split("/data/v1/")[1]    # "get/C/A/HS", stored in the manifest next to the params


def load_reporters(client: ComtradeClient | None, refresh: bool = False) -> set[int] | None:
    """Reporter codes from the cached reference file (D5.1). Downloads it when a client is given and the cache is
    missing or `refresh` is set. Returns None if there is no cache and no client (dry-run)."""
    path = landing.REFERENCE_DIR / "Reporters.json"
    if client is not None and (refresh or not path.exists()):
        raw = client.get_reference()
        parse_reporters(raw)                       # refuse to cache something we cannot read
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return parse_reporters(path.read_bytes()) if path.exists() else None


def planned_folder(job: Job, chunk: int = 0) -> str:
    return landing.response_dir(job.mode, job.level, job.hs, job.flow, list(job.periods), chunk)


class Runner:
    """Executes jobs one by one and lands the results. `client` only needs a `.get(params)` method."""

    def __init__(self, client, writer: landing.RunWriter, reporters: set[int]):
        self.client = client
        self.writer = writer
        self.reporters = reporters
        self.alarms = 0
        self.calls = 0
        self._next_chunk: dict[tuple, int] = {}      # split chunk numbers per (mode, level, hs, flow, periods)

    def _log(self, job: Job, params: dict, result, chunk: int, **extra) -> None:
        self.calls += 1
        fields = {
            "purpose": job.purpose, "endpoint": ENDPOINT, "request": params,
            "request_key": landing.request_key(ENDPOINT, params),
            "status": result.status, "attempts": result.attempts,
            "ok": False, "rows": None, "at_cap": False, "hash": None, "file": None, "error": "", "warnings": [],
        }
        fields.update(extra)
        self.writer.log_call(**fields)
        shown = fields["error"] or f"{fields['rows']} rows"
        print(f"  [{self.calls}] {job.mode}/{job.level}/{job.hs}/{job.flow}/{landing.period_label(list(job.periods))}"
              f"/chunk={chunk:02d}  HTTP {result.status}  {'ok' if fields['ok'] else 'FAILED'}  {shown}")

    def run_job(self, job: Job, chunk: int = 0) -> bool:
        """One call. Returns True if it produced a good answer. Splits by reporter when the cap is hit (D2)."""
        params = job.params()
        validate_request(params, self.reporters)
        result = self.client.get(params)

        if not result.ok:                                                   # D5.3
            self._log(job, params, result, chunk, error=result.error)
            return False

        if result.at_cap:                                                   # D5.2 / D2: truncated, so split
            self._log(job, params, result, chunk, rows=len(result.data), at_cap=True, error="at record cap")
            return self._split(job)

        if job.mode == "classic" and rows_not_clean_total(result.data):    # D6: the call fails
            self._log(job, params, result, chunk, rows=len(result.data), error="classic call returned breakdown rows")
            self.alarms += 1
            return False

        warnings = []
        if rows_outside_request(params, result.data):                       # D5.6 (cheap extra)
            warnings.append("rows_outside_request")
        if job.level == "world" and not job.reporters and max(job.periods) <= 2023 and not result.data:
            warnings.append("empty_world_call")                             # D5.5: must return rows
        if warnings:
            self.alarms += 1

        if job.purpose == "canary":
            # The canary is a health check, not data: logged in the manifest, no file (D5.5).
            self._log(job, params, result, chunk, ok=bool(result.data), rows=len(result.data),
                      hash=landing.data_hash(result.data), warnings=warnings,
                      error="" if result.data else "canary returned no rows")
            return bool(result.data)

        path = self.writer.write_response(planned_folder(job, chunk), result.body)   # zero-row responses too (D5.4)
        self._log(job, params, result, chunk, ok=True, rows=len(result.data), hash=landing.data_hash(result.data),
                  file=path, warnings=warnings)
        return True

    def _split(self, job: Job) -> bool:
        """Cut the reporter set in two and run both halves (D2). A single reporter cannot be split further."""
        universe = sorted(job.reporters or self.reporters)
        if len(universe) < 2:
            print("  cannot split further: a single reporter is at the cap")
            self.alarms += 1
            return False
        middle = len(universe) // 2
        ok = True
        for part in (universe[:middle], universe[middle:]):
            key = (job.mode, job.level, job.hs, job.flow, job.periods)
            self._next_chunk[key] = self._next_chunk.get(key, 0) + 1
            child = Job(job.mode, job.level, job.hs, job.flow, job.periods, tuple(part), job.purpose)
            ok = self.run_job(child, self._next_chunk[key]) and ok
        return ok


def validate_plan(jobs: list[Job], reporters: set[int] | None) -> None:
    """D5.1: check the whole plan before the first call. Raises AllowlistError."""
    if len(jobs) > DAILY_CALL_BUDGET:
        raise AllowlistError(f"plan has {len(jobs)} calls, daily budget is {DAILY_CALL_BUDGET}")
    for job in jobs:
        # Dry-run without a cached reference list cannot check reporter codes; the real run always can.
        check = job.params()
        if reporters is None:
            check.pop("reporterCode", None)
        validate_request(check, reporters)


def dry_run(name: str, jobs: list[Job], reporters: set[int] | None) -> None:
    all_jobs = [canary_job()] + jobs
    validate_plan(all_jobs, reporters)
    print(f"DRY RUN plan={name}: {len(jobs)} planned calls + 1 canary = {len(all_jobs)} requests. No API call is made.")
    if reporters is None:
        print("note: no cached reporter list, reporterCode of the canary was not checked "
              "(run `python -m oliveoil.pull reference` once).")
    for i, job in enumerate(all_jobs, 1):
        query = "&".join(f"{k}={v}" for k, v in sorted(job.params().items()))
        where = planned_folder(job) if job.purpose == "plan" else "(health check: manifest line only, no file)"
        print(f"{i:3d}  {job.purpose:6s}  {where}\n       {DATA_URL}?{query}")
    print(f"If a response hits the {all_jobs[0].params()['maxRecords']}-record cap the call is split by reporter: "
          "extra calls, not shown here.")


def run(name: str, out_root: Path = landing.RAW_ROOT) -> int:
    jobs = PLANS[name]()
    client = ComtradeClient()
    try:
        reporters = load_reporters(client)
        validate_plan([canary_job()] + jobs, reporters)       # nothing is called if any request is wrong
        return run_with(name, jobs, client, reporters, out_root)
    finally:
        client.close()


def run_with(name: str, jobs: list[Job], client, reporters: set[int], out_root: Path) -> int:
    """The run itself, separate from client creation so the self-check can use a fake client."""
    writer = landing.RunWriter(out_root)
    print(f"run folder: {writer.dir}")
    runner = Runner(client, writer, reporters)
    try:
        if not runner.run_job(canary_job()):
            print("canary failed: stopping before the plan (no _SUCCESS written)")
            return 2
        failed = sum(not runner.run_job(job) for job in jobs)
    except FatalApiError as exc:
        print(f"fatal: {exc}. Run stopped, no _SUCCESS written.")
        return 2
    writer.finish()
    print(f"done: {runner.calls} calls, {failed} failed, {runner.alarms} alarms. Manifest: {writer.manifest_path}")
    return 1 if failed or runner.alarms else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oliveoil.pull", description=__doc__.split("\n\n")[0])
    parser.add_argument("plan", choices=[*PLANS, "reference"])
    parser.add_argument("--dry-run", action="store_true", help="print the planned requests, call nothing")
    args = parser.parse_args(argv)

    if args.plan == "reference":
        if args.dry_run:
            print(f"DRY RUN: would download the public reporter list to {landing.REFERENCE_DIR}")
            return 0
        client = ComtradeClient()   # known limitation (review fix 10): the public download still needs a key in .env
        try:
            codes = load_reporters(client, refresh=True)
        finally:
            client.close()
        print(f"saved reporter list: {len(codes)} codes")
        return 0

    if args.dry_run:
        dry_run(args.plan, PLANS[args.plan](), load_reporters(None))
        return 0
    return run(args.plan)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AllowlistError, FatalApiError) as exc:
        print(f"ABORTED: {exc}")
        sys.exit(2)
