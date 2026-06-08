#!/usr/bin/env python3
"""Scan skill files for likely private data leakage."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


PATTERNS = {
    "phone": re.compile(r"(?<!\d)(?:\+?86[-\s]?)?1[3-9]\d{9}(?!\d)"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "wxid": re.compile(r"\bwxid_[A-Za-z0-9_-]{5,}\b"),
    "ip": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "secret": re.compile(r"(?i)\b(api[_-]?key|token|secret|password|passwd|pwd)\s*[:=]\s*[^,\s;]+"),
    "long_url": re.compile(r"https?://[^\s)>\"]{80,}"),
}
TEXT_SUFFIXES = {".md", ".yaml", ".yml", ".json", ".txt"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+")
    return parser.parse_args()


def iter_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            files.extend(child for child in path.rglob("*") if child.is_file() and child.suffix in TEXT_SUFFIXES)
        elif path.is_file() and path.suffix in TEXT_SUFFIXES:
            files.append(path)
    return sorted(files)


def main() -> int:
    args = parse_args()
    findings: list[str] = []
    for path in iter_files(args.paths):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                line_no = text.count("\n", 0, match.start()) + 1
                findings.append(f"{path}:{line_no}: {name}")
    if findings:
        print("Privacy check failed:")
        for finding in findings:
            print(finding)
        return 1
    print("Privacy check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

