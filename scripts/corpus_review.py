#!/usr/bin/env python3
"""Create a Nuwa-style review checkpoint for a private personal corpus."""

from __future__ import annotations

import argparse
import collections
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path


TZ_CN = timezone(timedelta(hours=8))
DIMENSIONS = [
    ("01-self-expression", "表达DNA", "句长、标点、开头结尾、口语/书面倾向"),
    ("02-decision-patterns", "判断模式", "证据、验证、风险、直接行动等信号"),
    ("03-social-writing", "公开表达", "朋友圈和可公开文本的表达边界"),
    ("04-communication-scenes", "沟通场景", "私聊、群聊、公开表达的差异"),
    ("05-anti-patterns", "反模式", "明确拒绝的表达和做事方式"),
    ("06-timeline-context", "时间线", "语料时间跨度和阶段性变化"),
]
SIGNAL_TERMS = ["直接", "真实", "证据", "验证", "不要", "问题", "风险", "落地", "数据", "用户", "产品", "部署", "复盘", "待确认"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--research-dir", help="Optional directory for six private research notes.")
    return parser.parse_args()


def read_records(path: Path) -> list[dict]:
    records = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def text_of(record: dict) -> str:
    return str(record.get("redacted_text") or record.get("text") or "").strip()


def parse_ts(value: object) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def fmt_ts(value: int) -> str:
    if not value:
        return "unknown"
    return datetime.fromtimestamp(value, tz=TZ_CN).strftime("%Y-%m-%d")


def pct(value: int, total: int) -> str:
    return "0.0%" if total == 0 else f"{value / total * 100:.1f}%"


def summarize(records: list[dict]) -> dict:
    texts = [text_of(record) for record in records if text_of(record)]
    timestamps = [parse_ts(record.get("timestamp")) for record in records if parse_ts(record.get("timestamp"))]
    source_counts = collections.Counter(record.get("source_kind", "unknown") for record in records)
    term_counts = {term: sum(1 for text in texts if term in text) for term in SIGNAL_TERMS}
    lengths = [len(text) for text in texts]
    scene_counts = collections.Counter(record.get("source_kind", "unknown") for record in records)
    monthly_counts: collections.Counter[str] = collections.Counter()
    for timestamp in timestamps:
        monthly_counts[datetime.fromtimestamp(timestamp, tz=TZ_CN).strftime("%Y-%m")] += 1
    return {
        "record_count": len(records),
        "source_counts": source_counts,
        "term_counts": collections.Counter(term_counts),
        "lengths": lengths,
        "time_start": min(timestamps) if timestamps else 0,
        "time_end": max(timestamps) if timestamps else 0,
        "scene_counts": scene_counts,
        "monthly_counts": monthly_counts,
    }


def render_review(summary: dict) -> str:
    total = summary["record_count"]
    source_lines = "\n".join(f"- {kind}: {count}" for kind, count in summary["source_counts"].most_common()) or "- none"
    term_lines = "\n".join(
        f"- `{term}`: {count} ({pct(count, total)})"
        for term, count in summary["term_counts"].most_common()
        if count
    ) or "- none"
    monthly_lines = "\n".join(f"- {month}: {count}" for month, count in summary["monthly_counts"].most_common(12)) or "- none"
    lengths = summary["lengths"]
    avg_len = round(sum(lengths) / len(lengths), 1) if lengths else 0
    sorted_lengths = sorted(lengths)
    median_len = sorted_lengths[len(sorted_lengths) // 2] if sorted_lengths else 0

    return f"""# Corpus Review Checkpoint

This checkpoint is generated from private local corpus data. It does not include raw message text.

## Scope

- Records: {total}
- Time range: {fmt_ts(summary["time_start"])} to {fmt_ts(summary["time_end"])}
- Average length: {avg_len}
- Median length: {median_len}

## Sources

{source_lines}

## Signal Terms

{term_lines}

## Recent / Dense Months

{monthly_lines}

## Nuwa-Style Dimension Status

| Dimension | Status | Evidence Need |
| --- | --- | --- |
| 表达DNA | ready | Use sentence shape, punctuation, openings/endings, recurring verbs. |
| 判断模式 | ready | Verify terms such as evidence, direct action, risk, product, deployment. |
| 公开表达 | partial | Needs enough Moments records or manually supplied public posts. |
| 沟通场景 | partial | Requires scene tags if private chat, group chat, and public writing should diverge. |
| 反模式 | partial | Needs extraction from repeated negative instructions and corrections. |
| 时间线 | ready | Use monthly density and timestamp range; do not overfit old phases. |

## Next Synthesis Rules

- Extract HOW Laolin thinks, not WHAT each message says.
- Treat repeated cross-scene patterns as candidate mental models.
- Promote a candidate model only when it recurs across at least two contexts and can guide a new answer.
- Put weak or scene-specific signals under decision heuristics, not core mental models.
- Keep raw messages out of the skill.
"""


def render_research_note(slug: str, title: str, focus: str, summary: dict) -> str:
    total = summary["record_count"]
    signals = ", ".join(f"{term}:{count}" for term, count in summary["term_counts"].most_common(8) if count)
    if not signals:
        signals = "none"
    return f"""# {title}

STATUS: generated-checkpoint

Focus: {focus}

## Corpus Evidence

- Records available: {total}
- Time range: {fmt_ts(summary["time_start"])} to {fmt_ts(summary["time_end"])}
- Top signal terms: {signals}

## Extraction Guidance

- Use this file as routing context only.
- Load `data/processed/style_evidence.md` for private evidence during synthesis.
- Do not copy raw message text into this research note or the final skill.

## Open Questions

- Which signals are stable across private chat, group chat, and public writing?
- Which signals are recent enough to represent current Laolin rather than an older phase?
- Which patterns are merely common Chinese phrasing and should not become a mental model?
"""


def write_research_notes(research_dir: Path, summary: dict) -> None:
    research_dir.mkdir(parents=True, exist_ok=True)
    for slug, title, focus in DIMENSIONS:
        (research_dir / f"{slug}.md").write_text(render_research_note(slug, title, focus, summary), encoding="utf-8")


def main() -> int:
    args = parse_args()
    records = read_records(Path(args.input))
    summary = summarize(records)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_review(summary), encoding="utf-8")
    if args.research_dir:
        write_research_notes(Path(args.research_dir), summary)
    print(f"Wrote corpus review for {len(records)} records to {output}")
    if args.research_dir:
        print(f"Wrote research checkpoint notes to {args.research_dir}")
    return 0 if records else 2


if __name__ == "__main__":
    raise SystemExit(main())

