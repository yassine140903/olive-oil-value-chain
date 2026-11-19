"""Raw landing zone: response files plus a manifest, in the run=<timestamp> layout of D4 (with `mode=` from D6).

    data/raw/comtrade/run=<UTC timestamp>/
        _manifest.jsonl    one line per call (failures included), see `RunWriter.log_call`
        _SUCCESS           written last: the run finished its planned calls (D5.7)
        mode=classic|plus/level=world|bilateral/hs=hs4|hs6/flow=X|M/period=YYYY/chunk=NN/response.json.gz

Raw is immutable: a file is written under a temp name, renamed when complete, and never overwritten.
The response is stored exactly as received, so nothing here changes a value.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from .client import PROJECT_ROOT

RAW_ROOT = PROJECT_ROOT / "data" / "raw" / "comtrade"
REFERENCE_DIR = PROJECT_ROOT / "data" / "raw" / "reference"   # Reporters.json etc. (data/raw/ is git-ignored)


def new_run_id() -> str:
    """`run=20261115T103000Z`: no colons, so it is a legal Windows folder name (D4)."""
    return "run=" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def request_key(endpoint: str, params: dict) -> str:
    """Canonical text of a request: endpoint plus sorted params, no key. Includes breakdownMode (D6), so an audit
    file can never be taken for a newer version of a classic call."""
    return json.dumps({"endpoint": endpoint, "params": params}, sort_keys=True, separators=(",", ":"))


def data_hash(data: list) -> str:
    """Hash of the `data` array only, rows sorted (D4). The wrapper has `elapsedTime`, which changes on every call,
    so hashing the whole response would flag every re-pull as a revision."""
    rows = sorted(json.dumps(row, sort_keys=True, separators=(",", ":")) for row in data)
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()


def period_label(periods: list[int]) -> str:
    return str(periods[0]) if len(periods) == 1 else f"{periods[0]}-{periods[-1]}"


def response_dir(mode: str, level: str, hs: str, flow: str, periods: list[int], chunk: int) -> str:
    """Folder of one call, relative to the run folder (always forward slashes, also in the manifest)."""
    return (f"mode={mode}/level={level}/hs={hs}/flow={flow}/period={period_label(periods)}/chunk={chunk:02d}")


def read_response(path: Path) -> dict:
    """Read a landed response file back."""
    with gzip.open(path, "rb") as f:
        return json.loads(f.read())


class RunWriter:
    """Writes one run. Create it, `write_response` / `log_call` for every call, `finish` at the end."""

    def __init__(self, root: Path = RAW_ROOT, run_id: str | None = None):
        self.run_id = run_id or new_run_id()
        self.dir = Path(root) / self.run_id
        self.dir.mkdir(parents=True, exist_ok=False)       # a run folder is never reused
        self.manifest_path = self.dir / "_manifest.jsonl"

    def write_response(self, rel_dir: str, body: bytes) -> str:
        """Store the response body as received, gzipped with mtime 0 so identical bodies give identical files (D4).
        Returns the file path relative to the run folder."""
        folder = self.dir / rel_dir
        final = folder / "response.json.gz"
        if final.exists():
            raise FileExistsError(f"raw files are never overwritten: {final}")
        folder.mkdir(parents=True, exist_ok=True)
        temp = folder / "response.json.gz.tmp"
        temp.write_bytes(gzip.compress(body, mtime=0))
        os.replace(temp, final)                            # rename only when complete
        return f"{rel_dir}/response.json.gz"

    def log_call(self, **fields) -> None:
        """Append one manifest line (D4, D5). Failed calls get a line too, with `file` = None.

        Fields used by pull.py: run, purpose (plan|canary), endpoint, request, request_key, status, ok, attempts,
        rows, at_cap, hash, file, error, warnings, logged_at. The API key is never part of `request`.
        """
        line = {"run": self.run_id, "logged_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **fields}
        with self.manifest_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, sort_keys=True) + "\n")

    def finish(self) -> None:
        """Written last. It only means the run reached the end of its planned calls (D5.7)."""
        (self.dir / "_SUCCESS").write_text("", encoding="utf-8")


def read_manifest(run_dir: Path) -> list[dict]:
    with (Path(run_dir) / "_manifest.jsonl").open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def verify_manifest(run_dir: Path) -> list[str]:
    """Check every `ok` line with a file: the file exists and its data hash matches the manifest (D5.7).
    Returns a list of problems, empty if all is well."""
    run_dir = Path(run_dir)
    problems = []
    for line in read_manifest(run_dir):
        if not (line["ok"] and line["file"]):
            continue
        path = run_dir / line["file"]
        if not path.exists():
            problems.append(f"missing file: {line['file']}")
            continue
        body = read_response(path)
        if data_hash(body["data"]) != line["hash"]:
            problems.append(f"hash mismatch: {line['file']}")
        if len(body["data"]) != line["rows"]:
            problems.append(f"row count mismatch: {line['file']}")
    return problems
