#!/usr/bin/env python3
"""Build a privacy-preserving style evidence digest from normalized corpus JSONL."""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import statistics
from pathlib import Path


PUNCTUATION = "，。！？；：、,.!?;:"
SIGNAL_TERMS = [
    "直接",
    "真实",
    "证据",
    "验证",
    "先",
    "再",
    "不要",
    "问题",
    "风险",
    "落地",
    "数据",
    "用户",
    "产品",
    "上线",
    "部署",
    "复盘",
    "结论",
    "待确认",
]
GENERIC_NGRAMS = {
    "这个",
    "就是",
    "然后",
    "因为",
    "所以",
    "可以",
    "一个",
    "没有",
    "什么",
    "还是",
    "不是",
    "如果",
    "我们",
    "你们",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Normalized corpus JSONL.")
    parser.add_argument("--output", required=True, help="Markdown evidence output.")
    parser.add_argument("--json-output", help="Optional JSON summary output.")
    parser.add_argument("--sample-size", type=int, default=30, help="Deterministic redacted samples.")
    parser.add_argument("--top", type=int, default=25, help="Top items per section.")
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


def pct(value: int, total: int) -> str:
    if total == 0:
        return "0.0%"
    return f"{value / total * 100:.1f}%"


def clean_for_ngrams(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "", text)


def top_ngrams(texts: list[str], n: int, top: int) -> list[tuple[str, int]]:
    counter: collections.Counter[str] = collections.Counter()
    for text in texts:
        clean = clean_for_ngrams(text)
        for index in range(0, max(0, len(clean) - n + 1)):
            gram = clean[index : index + n]
            if gram in GENERIC_NGRAMS:
                continue
            if gram.isdigit():
                continue
            counter[gram] += 1
    return counter.most_common(top)


def stable_sample(records: list[dict], sample_size: int) -> list[dict]:
    def key(record: dict) -> str:
        payload = f"{record.get('id', '')}:{text_of(record)}".encode("utf-8", errors="ignore")
        return hashlib.sha256(payload).hexdigest()

    useful = [record for record in records if len(text_of(record)) >= 12]
    return sorted(useful, key=key)[:sample_size]


def first_fragment(text: str, size: int = 12) -> str:
    return re.sub(r"\s+", " ", text).strip()[:size]


def last_fragment(text: str, size: int = 8) -> str:
    stripped = re.sub(r"\s+", " ", text).strip().rstrip(PUNCTUATION)
    return stripped[-size:]


def summarize(records: list[dict], top: int, sample_size: int) -> dict:
    texts = [text_of(record) for record in records if text_of(record)]
    lengths = [len(text) for text in texts]
    source_counts = collections.Counter(record.get("source_kind", "unknown") for record in records)
    punctuation_counts = collections.Counter(char for text in texts for char in text if char in PUNCTUATION)
    signal_counts = {term: sum(1 for text in texts if term in text) for term in SIGNAL_TERMS}
    openings = collections.Counter(first_fragment(text) for text in texts if len(text) >= 6)
    endings = collections.Counter(last_fragment(text) for text in texts if len(text) >= 6)
    question_count = sum(1 for text in texts if "?" in text or "？" in text)
    exclamation_count = sum(1 for text in texts if "!" in text or "！" in text)
    first_person_count = sum(1 for text in texts if any(term in text for term in ("我", "咱", "自己", "我们")))
    imperative_count = sum(1 for text in texts if any(term in text for term in ("先", "直接", "不要", "别", "记得", "你先")))

    return {
        "record_count": len(records),
        "source_counts": dict(source_counts),
        "char_count": sum(lengths),
        "length_avg": round(statistics.mean(lengths), 1) if lengths else 0,
        "length_median": round(statistics.median(lengths), 1) if lengths else 0,
        "length_p90": sorted(lengths)[int(len(lengths) * 0.9)] if lengths else 0,
        "question_count": question_count,
        "exclamation_count": exclamation_count,
        "first_person_count": first_person_count,
        "imperative_count": imperative_count,
        "punctuation": punctuation_counts.most_common(top),
        "signal_terms": sorted(signal_counts.items(), key=lambda item: (-item[1], item[0]))[:top],
        "top_2grams": top_ngrams(texts, 2, top),
        "top_3grams": top_ngrams(texts, 3, top),
        "top_4grams": top_ngrams(texts, 4, top),
        "openings": openings.most_common(top),
        "endings": endings.most_common(top),
        "samples": stable_sample(records, sample_size),
    }


def bullets(items: list[tuple[str, int]], total: int | None = None) -> str:
    if not items:
        return "- 无\n"
    lines = []
    for label, count in items:
        suffix = f" ({pct(count, total)})" if total else ""
        lines.append(f"- `{label}`: {count}{suffix}")
    return "\n".join(lines) + "\n"


def render_markdown(summary: dict) -> str:
    total = summary["record_count"]
    source_lines = bullets(list(summary["source_counts"].items()))
    sample_lines = []
    for record in summary["samples"]:
        text = text_of(record)
        if len(text) > 160:
            text = text[:157] + "..."
        sample_lines.append(f"- `{record.get('source_kind', 'unknown')}` {text}")
    if not sample_lines:
        sample_lines.append("- 无")

    return f"""# Style Evidence Digest

This file is generated from redacted local corpus data. It is evidence for style analysis, not a final persona profile.

## Corpus Scope

- Records: {summary["record_count"]}
- Characters: {summary["char_count"]}
- Average length: {summary["length_avg"]}
- Median length: {summary["length_median"]}
- P90 length: {summary["length_p90"]}

## Sources

{source_lines}
## Message Shapes

- Questions: {summary["question_count"]} ({pct(summary["question_count"], total)})
- Exclamations: {summary["exclamation_count"]} ({pct(summary["exclamation_count"], total)})
- First-person markers: {summary["first_person_count"]} ({pct(summary["first_person_count"], total)})
- Directive / action markers: {summary["imperative_count"]} ({pct(summary["imperative_count"], total)})

## Signal Terms

{bullets(summary["signal_terms"], total)}
## Frequent 2-Grams

{bullets(summary["top_2grams"])}
## Frequent 3-Grams

{bullets(summary["top_3grams"])}
## Frequent 4-Grams

{bullets(summary["top_4grams"])}
## Common Openings

{bullets(summary["openings"])}
## Common Endings

{bullets(summary["endings"])}
## Punctuation

{bullets(summary["punctuation"])}
## Redacted Samples

{chr(10).join(sample_lines)}

## Distillation Notes

- Use this digest with `prompts/distill_style_profile.md`.
- Do not copy long source snippets into the final skill.
- Treat low-frequency signals as weak evidence unless they align with repeated patterns.
"""


def main() -> int:
    args = parse_args()
    records = read_records(Path(args.input))
    summary = summarize(records, args.top, args.sample_size)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_markdown(summary), encoding="utf-8")
    if args.json_output:
        json_output = Path(args.json_output)
        json_output.parent.mkdir(parents=True, exist_ok=True)
        json_output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote evidence digest for {len(records)} records to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

