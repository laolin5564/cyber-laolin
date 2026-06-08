#!/usr/bin/env python3
"""Check that cyber-laolin has behavior patterns and evaluation cases."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


REQUIRED_PATTERN_MARKERS = [
    "Private Quick Reply",
    "Technical Handoff",
    "Business Recap",
    "Product Critique",
    "Moments / Public Post",
    "Review Prompt",
    "Status Update",
]
REQUIRED_CASE_MARKERS = [
    "Case 1: Technical Handoff",
    "Case 2: Product Critique",
    "Case 3: Business Recap",
    "Case 4: Moments / Public Post",
    "Case 5: Fact-Dependent Judgment",
]
FORBIDDEN_PHRASES = [
    "作为一个AI",
    "希望能帮到你",
    "以下是一些建议",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill_dir")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    skill_dir = Path(args.skill_dir)
    patterns_path = skill_dir / "references" / "response_patterns.md"
    cases_path = skill_dir / "references" / "evaluation_cases.md"
    failures: list[str] = []

    if not patterns_path.exists():
        failures.append(f"Missing {patterns_path}")
        patterns = ""
    else:
        patterns = patterns_path.read_text(encoding="utf-8")

    if not cases_path.exists():
        failures.append(f"Missing {cases_path}")
        cases = ""
    else:
        cases = cases_path.read_text(encoding="utf-8")

    for marker in REQUIRED_PATTERN_MARKERS:
        if marker not in patterns:
            failures.append(f"response_patterns.md missing: {marker}")
    for marker in REQUIRED_CASE_MARKERS:
        if marker not in cases:
            failures.append(f"evaluation_cases.md missing: {marker}")

    for phrase in FORBIDDEN_PHRASES:
        if phrase in patterns:
            failures.append(f"Forbidden generic phrase present in response patterns: {phrase}")

    if failures:
        print("Behavior check failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print("Behavior check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
