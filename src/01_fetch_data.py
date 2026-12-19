"""Stream, validate and fingerprint both releases before publishing raw files."""

import csv
import hashlib
import json
import time
from pathlib import Path

import requests

from common import FIELDS, MANIFEST, OWID, RAW, SOURCES, log, now


def inspect_csv(path: Path, primary: bool) -> dict:
    """Reject empty, truncated or structurally inconsistent records."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        cols = next(reader, [])
        expected = (
            {"country", "year", *FIELDS}
            if primary
            else {
                "year",
                "area",
                "electricity source",
                "generation (twh)",
                "capacity (gw)",
            }
        )
        missing = expected - {c.lower() for c in cols}
        if missing or len(set(cols)) != len(cols):
            raise ValueError(f"Invalid header, missing {missing}")
        rows = 0
        for rows, row in enumerate(reader, 1):
            if len(row) != len(cols):
                raise ValueError(f"Malformed row {rows}")
        if not rows:
            raise ValueError("No records")
    with path.open("rb") as f:
        return {
            "rows": rows,
            "columns": len(cols),
            "bytes": path.stat().st_size,
            "sha256": hashlib.file_digest(f, "sha256").hexdigest(),
        }


def fetch(name: str, record: dict, previous: dict) -> None:
    """Keep original provenance on cache hits and reject modified snapshots."""
    path = RAW / name
    if path.exists() and path.stat().st_size:
        meta = inspect_csv(path, name == OWID)
        if previous.get("sha256") and previous["sha256"] != meta["sha256"]:
            raise ValueError(f"Checksum mismatch for {name}")
        record.update(previous)
        record.pop("error", None)
        record.update(
            http_status=previous.get("http_status"),
            downloaded_at=previous.get("downloaded_at"),
            **meta,
        )
        return
    temp = path.with_suffix(".part")
    url = record["url"]
    for attempt in range(4):
        try:
            with requests.get(
                url,
                headers={
                    "User-Agent": "IndiaGridAnalysis/1.0 (public electricity research)"
                },
                timeout=(10, 60),
                stream=True,
            ) as response:
                record.update(http_status=response.status_code, attempted_at=now())
                response.raise_for_status()
                with temp.open("wb") as out:
                    for block in response.iter_content(262144):
                        out.write(block)
            if name != OWID and temp.stat().st_size < 2048:
                with temp.open() as f:
                    target = next(csv.DictReader(f), {}).get("new_url")
                if (
                    target
                    == "https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_yearly_global.csv"
                    and url != target
                    and attempt < 3
                ):
                    record.update(
                        notice_http_status=response.status_code,
                        notice_bytes=temp.stat().st_size,
                        data_url=target,
                    )
                    url = target
                    log("source_moved", **record)
                    continue
            record.update(downloaded_at=now(), **inspect_csv(temp, name == OWID))
            temp.replace(path)
            return
        except (requests.RequestException, ValueError, csv.Error) as exc:
            log("retry_failed", url=url, attempt=attempt + 1, error=str(exc))
            if attempt == 3:
                raise
            time.sleep(2**attempt)
        finally:
            temp.unlink(missing_ok=True)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    records = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    for name, url in SOURCES.items():
        record = {
            "url": url,
            "http_status": None,
            "downloaded_at": None,
            "rows": None,
            "columns": None,
            "bytes": None,
        }
        try:
            fetch(name, record, records.get(name, {}))
            log("verified", file=name, **record)
        except (requests.RequestException, ValueError, csv.Error, OSError) as exc:
            record.update(error=str(exc))
            log("error" if name == OWID else "warning", **record)
            if name == OWID:
                raise
        records[name] = record
    temp = MANIFEST.with_suffix(".part")
    temp.write_text(json.dumps(records, indent=2) + "\n")
    temp.replace(MANIFEST)


if __name__ == "__main__":
    main()
