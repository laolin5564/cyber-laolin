#!/usr/bin/env python3
"""Copy distilled profile artifacts into the cyber-laolin skill."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path


PLACEHOLDER_MARKER = "PROFILE_STATUS: placeholder"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-dir", default="skills/cyber-laolin", help="Skill directory.")
    parser.add_argument("--evidence", required=True, help="Generated style evidence Markdown.")
    parser.add_argument(
        "--manual-profile",
        help="Distilled style_profile.md created from prompts/distill_style_profile.md.",
    )
    parser.add_argument(
        "--force-placeholder",
        action="store_true",
        help="Overwrite style_profile.md with a placeholder when no manual profile is provided.",
    )
    return parser.parse_args()


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize_evidence_digest(markdown: str) -> str:
    """Remove private sample lines before copying evidence into the skill."""
    lines = markdown.splitlines()
    output: list[str] = []
    hidden_section = ""
    private_sections = {
        "## Frequent 2-Grams",
        "## Frequent 3-Grams",
        "## Frequent 4-Grams",
        "## Common Openings",
        "## Common Endings",
        "## Redacted Samples",
    }
    for line in lines:
        stripped = line.strip()
        if stripped in private_sections:
            output.append(line)
            output.append("")
            output.append("- Private fragments are kept only in `data/processed/style_evidence.md` and are not copied into the skill.")
            hidden_section = stripped
            continue
        if hidden_section and line.startswith("## "):
            hidden_section = ""
        if not hidden_section:
            output.append(line)
    return "\n".join(output).strip() + "\n"


def main() -> int:
    args = parse_args()
    skill_dir = Path(args.skill_dir)
    references = skill_dir / "references"
    references.mkdir(parents=True, exist_ok=True)

    evidence_text = sanitize_evidence_digest(Path(args.evidence).read_text(encoding="utf-8"))
    (references / "evidence_digest.md").write_text(
        f"# Evidence Digest\n\nUPDATED_AT: {stamp()}\n\n{evidence_text}",
        encoding="utf-8",
    )

    style_path = references / "style_profile.md"
    if args.manual_profile:
        profile_text = Path(args.manual_profile).read_text(encoding="utf-8").strip()
        style_path.write_text(f"{profile_text}\n\nUPDATED_AT: {stamp()}\n", encoding="utf-8")
        print(f"Updated {style_path} from {args.manual_profile}")
    elif args.force_placeholder or not style_path.exists():
        style_path.write_text(
            "# Cyber Laolin Style Profile\n\n"
            "PROFILE_STATUS: placeholder\n\n"
            "Evidence has been generated, but no distilled profile has been supplied yet.\n"
            "Use prompts/distill_style_profile.md to create data/processed/style_profile.md.\n",
            encoding="utf-8",
        )
        print(f"Wrote placeholder {style_path}")
    else:
        current = style_path.read_text(encoding="utf-8")
        if PLACEHOLDER_MARKER in current:
            print(f"Kept placeholder {style_path}; pass --manual-profile to replace it.")
        else:
            print(f"Kept existing distilled {style_path}.")

    print(f"Updated {references / 'evidence_digest.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
