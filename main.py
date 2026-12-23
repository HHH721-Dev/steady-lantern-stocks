#!/usr/bin/env python3
"""Offline sandbox entrypoint for predicted-stocks-week-01.

Copies the bind receipt next to this file to /output/PREDICTED.json.
No third-party imports and no network access are needed.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "PREDICTED.json"
OUT_DIR = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", os.environ.get("PREDICTED_OUTPUT_DIR", "/output")))
DST = OUT_DIR / "PREDICTED.json"


def main() -> int:
    if not SRC.is_file():
        raise SystemExit(f"missing bind receipt: {SRC}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC, DST)
    os.chmod(DST, 0o644)
    print(f"copied {SRC.name} -> {DST}")
    print(f"RACE_COMMIT8={os.environ.get('RACE_COMMIT8', '').strip().lower()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
