#!/usr/bin/env python3
"""Create a private human review pack from redacted self-authored corpus records."""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
from pathlib import Path

from semantic_distill import classify, scene_of, text_of


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--per-bucket", type=int, default=4)
    parser.add_argument("--max-chars", type=int, default=140)
    return parser.parse_args()


def read_records(path: Path) -> list[dict]:
    records: list[dict] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def stable_key(record: dict, label: str) -> str:
    seed = f"{record.get('id', '')}\x1f{label}\x1f{text_of(record)}"
    return hashlib.sha256(seed.encode("utf-8", errors="ignore")).hexdigest()


def truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."


def bucket_records(records: list[dict], per_bucket: int) -> dict[tuple[str, str], list[dict]]:
    buckets: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    for record in records:
        text = text_of(record)
        if not text:
            continue
        scene = scene_of(record)
        labels = classify(text) or {"unclassified"}
        for label in labels:
            buckets[(scene, label)].append(record)

    selected: dict[tuple[str, str], list[dict]] = {}
    for key, items in buckets.items():
        label = key[1]
        selected[key] = sorted(items, key=lambda item: stable_key(item, label))[:per_bucket]
    return selected


def render_review_pack(records: list[dict], buckets: dict[tuple[str, str], list[dict]], max_chars: int) -> str:
    lines = [
        "# Cyber Laolin Private Review Pack",
        "",
        "This file is private and generated for human calibration only.",
        "",
        "It contains redacted snippets from local self-authored corpus records. Do not copy this file into the skill.",
        "",
        "## How To Review",
        "",
        "- Mark `keep` when the label and scene feel right.",
        "- Mark `wrong-label` when the semantic label is off.",
        "- Mark `not-me` if the style should not influence the skill.",
        "- Mark `public-risk` if the wording is too private for public style use.",
        "- Add short notes only; do not restore private details.",
        "",
        f"Total records considered: {len(records)}",
        "",
    ]

    for (scene, label), items in sorted(buckets.items()):
        lines.extend([f"## {scene} / {label}", ""])
        lines.append("| Review | ID | Date | Snippet |")
        lines.append("| --- | --- | --- | --- |")
        for record in items:
            snippet = truncate(text_of(record).replace("|", "\\|"), max_chars)
            date = str(record.get("datetime") or "")[:10] or "unknown"
            record_id = str(record.get("id") or "")[:12]
            lines.append(f"|  | `{record_id}` | {date} | {snippet} |")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    records = read_records(Path(args.input))
    buckets = bucket_records(records, args.per_bucket)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_review_pack(records, buckets, args.max_chars), encoding="utf-8")
    print(f"Wrote private review pack with {len(buckets)} buckets to {output}")
    return 0 if records else 2


if __name__ == "__main__":
    raise SystemExit(main())

