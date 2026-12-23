#!/usr/bin/env python3
"""Offline sandbox entrypoint: copy the bind receipt to /output/PREDICTED.json."""
from pathlib import Path
import shutil

SRC = Path(__file__).resolve().parent / "PREDICTED.json"
DST = Path("/output/PREDICTED.json")

def main() -> None:
    DST.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC, DST)

if __name__ == "__main__":
    main()
