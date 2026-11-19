"""Small self-checks for the silent-failure guards of D5 (allowlist, manifest, cap). D10: no broad test suite.

    uv run python -m oliveoil.selfcheck

Nothing here touches the real API or the real data folder: HTTP is faked and files go to a temp folder.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import httpx

from . import client as client_module
from . import landing
from .allowlist import AllowlistError, chunk_periods, rows_not_clean_total, validate_request
from .client import CallResult, ComtradeClient, FatalApiError
from .plans import PLANS, Job, canary_job
from .pull import planned_folder, run_with, validate_plan

GOOD = {"period": "2023", "cmdCode": "1509,1510", "flowCode": "X", "breakdownMode": "classic",
        "maxRecords": 100000, "partnerCode": 0}


def must_fail(params: dict, reporters=None) -> None:
    try:
        validate_request(params, reporters)
    except AllowlistError:
        return
    raise AssertionError(f"allowlist accepted a bad request: {params}")


def check_allowlist() -> None:
    validate_request(GOOD)
    must_fail({**GOOD, "foo": 1})                              # unknown parameter name is silently ignored by the API
    must_fail({**GOOD, "flowCode": "X,RX"})                    # flow outside {X, M}
    must_fail({**GOOD, "period": "2023,1900"})                 # API would silently drop 1900
    must_fail({**GOOD, "period": ",".join(str(y) for y in range(2012, 2025))})    # 13 periods
    must_fail({**GOOD, "cmdCode": "1509,150999"})              # API would silently drop 150999
    must_fail({**GOOD, "breakdownMode": "complete"})
    must_fail({**GOOD, "breakdownMode": "full"})               # the API rejects "full" with HTTP 400; its value is "plus"
    validate_request({**GOOD, "breakdownMode": "plus"})        # plus = full breakdown (D6; the API value is plus, amended)
    must_fail({k: v for k, v in GOOD.items() if k != "maxRecords"})   # cap check needs an explicit maxRecords
    must_fail({**GOOD, "reporterCode": "380"})                 # no reference list given
    must_fail({**GOOD, "reporterCode": "380,99999"}, {380, 724})   # unknown reporter inside a list
    validate_request({**GOOD, "reporterCode": "380,724"}, {380, 724})

    assert [len(c) for c in chunk_periods(list(range(2012, 2026)), 99)] == [12, 2]    # never more than 12
    assert chunk_periods([2012, 2013, 2014], 1) == [[2012], [2013], [2014]]

    for name, make in PLANS.items():                           # every real plan passes its own allowlist
        validate_plan([canary_job()] + make(), None)
    assert [len(make()) for make in PLANS.values()] == [56, 4, 9]
    assert {job.mode for job in PLANS["audit"]()} == {"plus"}        # the audit sends plus, and says so in the folder
    assert all("/mode=plus/" in "/" + planned_folder(job) for job in PLANS["audit"]())

    # Review fix 4: classic clean-total check. Text comparison, and a missing field is a violation.
    clean = {"customsCode": "C00", "motCode": 0, "partner2Code": 0}
    assert rows_not_clean_total([clean, {**clean, "motCode": "0", "partner2Code": "0"}]) == 0     # "0" and 0 both pass
    assert rows_not_clean_total([{**clean, "motCode": 1}]) == 1
    for field in clean:
        assert rows_not_clean_total([{k: v for k, v in clean.items() if k != field}]) == 1       # missing field fails


def api_response(rows: list[dict]) -> CallResult:
    body = json.dumps({"elapsedTime": 0.1, "count": len(rows), "data": rows, "error": ""}).encode()
    return CallResult(ok=True, status=200, attempts=1, body=body, data=rows, count=len(rows))


class FakeClient:
    """Stands in for ComtradeClient. Behaviour is chosen by the request."""

    def get(self, params: dict) -> CallResult:
        period, reporters = params["period"], params.get("reporterCode", "")
        clean = {"period": int(period), "flowCode": params["flowCode"], "cmdCode": "1509",
                 "customsCode": "C00", "motCode": 0, "partner2Code": 0, "primaryValue": 10.0, "netWgt": 2.0}
        if period == "2013":
            return CallResult(ok=False, status=500, attempts=3, error="HTTP 500")
        if period == "2014":                                   # classic call that contains a breakdown row
            return api_response([{**clean, "customsCode": "C03"}])
        if period == "2015":                                   # valid but empty: must still be landed (D5.4)
            return api_response([])
        if period == "2016" and (not reporters or len(reporters.split(",")) > 100):
            result = api_response([clean] * 3)                 # pretend the cap was reached
            result.at_cap = True
            return result
        return api_response([clean, {**clean, "primaryValue": 5.0}])


def check_manifest() -> None:
    reporters = set(range(1, 200)) | {380}      # 200 codes: two halves of 100
    jobs = [Job("classic", "world", "hs4", "X", (y,)) for y in (2012, 2013, 2014, 2015, 2016)]
    with tempfile.TemporaryDirectory() as tmp:
        exit_code = run_with("selfcheck", jobs, FakeClient(), reporters, Path(tmp))
        (run_dir,) = Path(tmp).iterdir()
        lines = landing.read_manifest(run_dir)

        assert exit_code == 1                                  # failures happened, run still finished
        assert (run_dir / "_SUCCESS").exists()
        assert landing.verify_manifest(run_dir) == []          # every ok line: file exists, hash and rows match
        by_period = {}
        for line in lines:
            by_period.setdefault(line["request"]["period"], []).append(line)

        assert by_period["2023"][0]["purpose"] == "canary" and by_period["2023"][0]["file"] is None
        assert by_period["2012"][0]["ok"] and by_period["2012"][0]["file"].endswith("chunk=00/response.json.gz")
        assert not by_period["2013"][0]["ok"] and by_period["2013"][0]["file"] is None     # failed: line, no file
        assert not by_period["2014"][0]["ok"] and "breakdown" in by_period["2014"][0]["error"]
        assert by_period["2015"][0]["ok"] and by_period["2015"][0]["rows"] == 0 and by_period["2015"][0]["file"]
        assert by_period["2015"][0]["warnings"] == ["empty_world_call"]   # D5.5
        split = by_period["2016"]                              # at cap -> failure line, then two reporter chunks
        assert [(l["ok"], l["at_cap"]) for l in split] == [(False, True), (True, False), (True, False)]
        assert "chunk=01" in split[1]["file"] and "chunk=02" in split[2]["file"]
        assert split[1]["request"]["reporterCode"] != split[2]["request"]["reporterCode"]
        assert not list(run_dir.rglob("*.tmp"))                # no half-written files left behind

        # Same data written twice gives byte-identical files and the same hash (D4: mtime 0, hash of data only).
        body = api_response([{"a": 1}, {"b": 2}]).body
        assert (landing.data_hash([{"a": 1}, {"b": 2}]) == landing.data_hash([{"b": 2}, {"a": 1}]))
        writer = landing.RunWriter(Path(tmp), "run=test")
        first = writer.write_response("x/chunk=00", body)
        assert (writer.dir / first).read_bytes() == landing.gzip.compress(body, mtime=0)
        try:
            writer.write_response("x/chunk=00", body)
        except FileExistsError:
            pass
        else:
            raise AssertionError("a raw file was overwritten")


def check_client() -> None:
    """Retries, cap detection and key hygiene, against a fake HTTP layer."""
    secret = "SECRET-KEY-VALUE"
    answers = iter([500, 500, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Ocp-Apim-Subscription-Key"] == secret and secret not in str(request.url)
        code = next(answers)
        return httpx.Response(code, json={"count": 2, "data": [{"x": 1}, {"x": 2}], "error": ""})

    client = ComtradeClient(api_key=secret, throttle=0, backoff=0)
    client._http = httpx.Client(transport=httpx.MockTransport(handler))
    result = client.get({**GOOD, "maxRecords": 2})
    assert result.ok and result.attempts == 3 and result.at_cap       # 2 rows with maxRecords 2 = truncated

    def refuse(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "bad key"})

    client._http = httpx.Client(transport=httpx.MockTransport(refuse))
    try:
        client.get(GOOD)
    except FatalApiError as exc:
        assert secret not in str(exc)
    else:
        raise AssertionError("a refused key must stop the run")

    def bad_request(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "bad"})

    client._http = httpx.Client(transport=httpx.MockTransport(bad_request))
    result = client.get(GOOD)
    assert not result.ok and result.attempts == 1                     # 400 is not retried


def fake_client(handler, **kwargs) -> ComtradeClient:
    client = ComtradeClient(api_key="k", throttle=0, backoff=0, **kwargs)
    client._http = httpx.Client(transport=httpx.MockTransport(handler))
    return client


def check_quota_stop() -> None:
    """Review fix 8: any 429 followed by a failed call stops the run; a passing 429 is still retried."""
    steps = iter([429, 429, "timeout"])

    def quota(request: httpx.Request) -> httpx.Response:
        step = next(steps)
        if step == "timeout":
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(step)

    try:
        fake_client(quota).get(GOOD)
    except FatalApiError as exc:
        assert "429" in str(exc)
    else:
        raise AssertionError("429, 429, timeout must stop the run")

    steps = iter([429, 200])
    result = fake_client(lambda request: httpx.Response(next(steps), json={"count": 1, "data": [{"x": 1}], "error": ""})
                         ).get(GOOD)
    assert result.ok and result.attempts == 2


def check_request_budget() -> None:
    """Review fix 7: the per-run request limit raises FatalApiError, and the runner turns that into a stopped run."""
    assert client_module.REQUEST_LIMIT_PER_RUN == 450

    client = fake_client(lambda request: httpx.Response(400), request_limit=2)      # 400: one request per call
    client.get(GOOD)
    client.get(GOOD)
    assert client.requests_sent == 2
    try:
        client.get(GOOD)
    except FatalApiError as exc:
        assert "request limit" in str(exc) and client.requests_sent == 2            # refused BEFORE sending
    else:
        raise AssertionError("the request limit was not enforced")

    rows = [{"period": 2023, "flowCode": "X", "cmdCode": "1509", "customsCode": "C00", "motCode": 0, "partner2Code": 0}]
    client = fake_client(lambda request: httpx.Response(200, json={"count": 1, "data": rows, "error": ""}),
                         request_limit=2)
    jobs = [Job("classic", "world", "hs4", "X", (2023,)), Job("classic", "world", "hs4", "M", (2023,))]
    with tempfile.TemporaryDirectory() as tmp:
        exit_code = run_with("selfcheck", jobs, client, set(range(1, 200)) | {380}, Path(tmp))   # canary + job 1, then stop
        (run_dir,) = Path(tmp).iterdir()
        assert exit_code == 2 and not (run_dir / "_SUCCESS").exists()
        assert len(landing.read_manifest(run_dir)) == 2


def main() -> None:
    check_allowlist()
    print("allowlist: ok")
    check_manifest()
    print("manifest and landing: ok")
    check_client()
    print("client (retries, cap, key hygiene): ok")
    check_quota_stop()
    print("quota stop on 429: ok")
    check_request_budget()
    print("request budget per run: ok")


if __name__ == "__main__":
    main()
