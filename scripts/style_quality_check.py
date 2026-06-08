#!/usr/bin/env python3
"""Check cyber-laolin skill structure before installation."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


REQUIRED_SKILL_SECTIONS = [
    "Purpose",
    "Activation",
    "Required Context",
    "Workflow",
    "Answer Protocol",
    "Privacy Boundaries",
    "If Profile Is Empty",
]
REQUIRED_PROFILE_SECTIONS = [
    "Voice Signature",
    "Mental Models",
    "Decision Heuristics",
    "Expression DNA",
    "Anti-Patterns",
    "Honest Boundaries",
]
REQUIRED_REFERENCE_FILES = [
    "privacy_boundaries.md",
    "distillation_framework.md",
    "response_patterns.md",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill_dir")
    return parser.parse_args()


def has_heading(content: str, heading: str) -> bool:
    return bool(re.search(rf"^##\s+{re.escape(heading)}\s*$", content, re.MULTILINE))


def main() -> int:
    args = parse_args()
    skill_dir = Path(args.skill_dir)
    skill_md = skill_dir / "SKILL.md"
    profile_md = skill_dir / "references" / "style_profile.md"
    if not skill_md.exists():
        print(f"Missing {skill_md}")
        return 1
    if not profile_md.exists():
        print(f"Missing {profile_md}")
        return 1
    references_dir = skill_dir / "references"

    skill = skill_md.read_text(encoding="utf-8")
    profile = profile_md.read_text(encoding="utf-8")
    failures: list[str] = []
    for heading in REQUIRED_SKILL_SECTIONS:
        if not has_heading(skill, heading):
            failures.append(f"SKILL.md missing section: {heading}")
    for heading in REQUIRED_PROFILE_SECTIONS:
        if heading not in profile:
            failures.append(f"style_profile.md missing marker: {heading}")
    for file_name in REQUIRED_REFERENCE_FILES:
        if not (references_dir / file_name).exists():
            failures.append(f"missing reference file: {file_name}")
    if "PROFILE_STATUS: placeholder" in profile:
        failures.append("style_profile.md is still placeholder")
    if "raw message" in skill.lower() and "Do not" not in skill:
        failures.append("SKILL.md mentions raw messages without an explicit prohibition")

    if failures:
        print("Style quality check failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("Style quality check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
