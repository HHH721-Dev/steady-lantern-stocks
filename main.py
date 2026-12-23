#!/usr/bin/env python3
"""Offline sandbox entrypoint for predicted-stocks-week-01.

Copies the bind receipt next to this file to /output/PREDICTED.json and
prints RACE_COMMIT8. No network access; imports only safe stdlib logic.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from bot import commit8_from_env

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "PREDICTED.json"
OUT_DIR = Path(os.environ.get("PREDICTED_OUTPUT_DIR", "/output"))
DST = OUT_DIR / "PREDICTED.json"


def main() -> int:
    if not SRC.is_file():
        raise SystemExit(f"missing bind receipt: {SRC}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC, DST)
    print(f"copied {SRC.name} -> {DST}")
    print(f"RACE_COMMIT8={commit8_from_env()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
