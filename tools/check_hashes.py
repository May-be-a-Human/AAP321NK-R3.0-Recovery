#!/usr/bin/env python3
"""Verify repository files listed in SHA256SUMS (cross-platform, stdlib only)."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMS = ROOT / "SHA256SUMS"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    if not SUMS.is_file():
        print(f"missing {SUMS}", file=sys.stderr)
        return 1
    checked = 0
    failed = 0
    for raw in SUMS.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            print(f"[BAD LINE] {raw}")
            failed += 1
            continue
        expected, rel = parts[0].lower(), parts[1].lstrip("*").strip()
        path = ROOT / rel
        checked += 1
        if not path.is_file():
            print(f"[MISSING] {rel}")
            failed += 1
            continue
        actual = sha256_file(path)
        if actual != expected:
            print(f"[MISMATCH] {rel}\n  expected {expected}\n  actual   {actual}")
            failed += 1
        else:
            print(f"[ok] {rel}")
    print(f"{checked} files checked; " + ("all OK" if failed == 0 else f"{failed} problem(s)"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
