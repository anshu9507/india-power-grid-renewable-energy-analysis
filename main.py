"""Run the five analysis stages in order with JSON event logs."""

import subprocess
import sys
import time

from src.common import REPORT, ROOT, log


def main() -> None:
    for i in range(1, 6):
        (script,) = (ROOT / "src").glob(f"{i:02}_*.py")
        start = time.monotonic()
        log("started", stage=script.name)
        try:
            subprocess.run([sys.executable, str(script)], check=True, cwd=ROOT)
        except subprocess.CalledProcessError as exc:
            log("failed", stage=script.name, code=exc.returncode)
            raise SystemExit(exc.returncode) from exc
        log("completed", stage=script.name, seconds=round(time.monotonic() - start, 3))
    log("report", path=str(REPORT), bytes=REPORT.stat().st_size)


if __name__ == "__main__":
    main()
