#!/usr/bin/env python3
"""Extract the user's own WeChat/Moments text into a normalized JSONL corpus."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Iterable


TEXT_SUFFIXES = {".txt", ".md"}
CSV_SUFFIXES = {".csv"}
JSON_SUFFIXES = {".json", ".jsonl"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | CSV_SUFFIXES | JSON_SUFFIXES
ENCODINGS = ("utf-8-sig", "utf-8", "gb18030")

TEXT_FIELDS = (
    "text",
    "message",
    "msg",
    "content",
    "body",
    "memo",
    "caption",
    "moment",
    "朋友圈",
    "内容",
    "消息",
    "聊天内容",
    "文本",
)
SPEAKER_FIELDS = (
    "speaker",
    "sender",
    "from",
    "author",
    "name",
    "nickname",
    "talker",
    "is_sender",
    "is_self",
    "发送人",
    "发言人",
    "昵称",
    "用户名",
    "备注",
)
TIME_FIELDS = (
    "time",
    "timestamp",
    "created_at",
    "create_time",
    "date",
    "datetime",
    "发送时间",
    "时间",
    "日期",
)
SELF_VALUES = {"1", "true", "yes", "y", "me", "self", "mine", "我", "自己", "本人"}

TEXT_HEADER_PATTERNS = [
    re.compile(
        r"^\[?(?P<timestamp>\d{4}[-/年]\d{1,2}[-/月]\d{1,2}(?:日)?\s+\d{1,2}:\d{2}(?::\d{2})?)\]?\s+(?P<speaker>[^:：\t]{1,60})[:：\t]\s*(?P<text>.*)$"
    ),
    re.compile(
        r"^(?P<timestamp>\d{4}[-/]\d{1,2}[-/]\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?)\s+(?P<speaker>.{1,60})$"
    ),
    re.compile(r"^(?P<speaker>[^:：\t]{1,60})[:：\t]\s*(?P<text>.+)$"),
]

SKIP_TEXT_PATTERNS = [
    re.compile(r"^\s*$"),
    re.compile(r"^\[?(图片|表情|语音|视频|文件|位置|链接|转账|红包)\]?$"),
    re.compile(r"撤回了一条消息"),
    re.compile(r"^以下为新消息"),
    re.compile(r"^-{2,}\s*\d{4}"),
]

REDACTIONS = [
    (re.compile(r"(?i)\b(api[_-]?key|token|secret|password|passwd|pwd)\s*[:=]\s*[^,\s;]+"), r"\1=[SECRET]"),
    (re.compile(r"https?://[^\s]+"), "[URL]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?86[-\s]?)?1[3-9]\d{9}(?!\d)"), "[PHONE]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[IP]"),
    (re.compile(r"微信号[:：]?\s*[A-Za-z][-_A-Za-z0-9]{5,19}"), "微信号[WECHAT_ID]"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", nargs="+", required=True, help="Input files or directories.")
    parser.add_argument("--output", required=True, help="Output JSONL path.")
    parser.add_argument(
        "--speaker",
        default="",
        help="Comma-separated self aliases, such as '老林,laolin,微信昵称'.",
    )
    parser.add_argument(
        "--source-kind",
        choices=("auto", "chat", "moments"),
        default="auto",
        help="Source kind. In auto mode, filenames containing moments/朋友圈 are treated as Moments.",
    )
    parser.add_argument(
        "--assume-all-self",
        action="store_true",
        help="Treat records without a speaker field as self-authored.",
    )
    parser.add_argument("--min-chars", type=int, default=2, help="Drop messages shorter than this.")
    parser.add_argument("--max-chars", type=int, default=2000, help="Drop messages longer than this.")
    parser.add_argument("--no-redact", action="store_true", help="Keep text unredacted in redacted_text.")
    return parser.parse_args()


def read_text(path: Path) -> str:
    for encoding in ENCODINGS:
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("unknown", b"", 0, 1, f"Unable to decode {path}")


def iter_input_files(paths: list[str]) -> Iterable[Path]:
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            for child in sorted(path.rglob("*")):
                if child.is_file() and child.suffix.lower() in SUPPORTED_SUFFIXES:
                    yield child
        elif path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            yield path


def normalize_source_kind(path: Path, requested: str) -> str:
    if requested != "auto":
        return requested
    lowered = str(path).lower()
    if "moments" in lowered or "朋友圈" in str(path):
        return "moments"
    return "chat"


def split_aliases(raw: str) -> set[str]:
    return {item.strip().casefold() for item in raw.split(",") if item.strip()}


def pick_field(record: dict, names: tuple[str, ...]) -> str:
    lowered = {str(key).strip().casefold(): key for key in record.keys()}
    for name in names:
        key = lowered.get(name.casefold())
        if key is not None and record.get(key) is not None:
            return str(record[key]).strip()
    for key, value in record.items():
        key_text = str(key).strip().casefold()
        if any(name.casefold() in key_text for name in names) and value is not None:
            return str(value).strip()
    return ""


def redact(text: str) -> str:
    redacted = text
    for pattern, replacement in REDACTIONS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def should_skip_text(text: str, min_chars: int, max_chars: int) -> bool:
    stripped = text.strip()
    if len(stripped) < min_chars or len(stripped) > max_chars:
        return True
    return any(pattern.search(stripped) for pattern in SKIP_TEXT_PATTERNS)


def is_self_record(
    speaker: str,
    record: dict,
    aliases: set[str],
    source_kind: str,
    assume_all_self: bool,
) -> bool:
    if source_kind == "moments" and (assume_all_self or not speaker):
        return True
    for key in SPEAKER_FIELDS:
        value = pick_field(record, (key,))
        if value.strip().casefold() in SELF_VALUES:
            return True
    if not speaker:
        return assume_all_self
    if not aliases:
        return assume_all_self
    return speaker.strip().casefold() in aliases


def make_id(path: Path, line_no: int, text: str) -> str:
    payload = f"{path}:{line_no}:{text}".encode("utf-8", errors="ignore")
    return hashlib.sha256(payload).hexdigest()[:16]


def normalize_record(
    path: Path,
    line_no: int,
    source_kind: str,
    speaker: str,
    timestamp: str,
    text: str,
    no_redact: bool,
) -> dict:
    clean_text = re.sub(r"\s+", " ", text).strip()
    redacted_text = clean_text if no_redact else redact(clean_text)
    return {
        "id": make_id(path, line_no, clean_text),
        "source_file": str(path),
        "source_kind": source_kind,
        "line_no": line_no,
        "timestamp": timestamp,
        "speaker": speaker,
        "text": clean_text,
        "redacted_text": redacted_text,
        "char_count": len(clean_text),
    }


def parse_csv(path: Path, source_kind: str, args: argparse.Namespace, aliases: set[str]) -> Iterable[dict]:
    text = read_text(path)
    rows = csv.DictReader(text.splitlines())
    if rows.fieldnames:
        for index, row in enumerate(rows, start=2):
            message = pick_field(row, TEXT_FIELDS)
            speaker = pick_field(row, SPEAKER_FIELDS)
            timestamp = pick_field(row, TIME_FIELDS)
            if not is_self_record(speaker, row, aliases, source_kind, args.assume_all_self):
                continue
            if should_skip_text(message, args.min_chars, args.max_chars):
                continue
            yield normalize_record(path, index, source_kind, speaker, timestamp, message, args.no_redact)
        return

    for index, row in enumerate(csv.reader(text.splitlines()), start=1):
        values = [cell.strip() for cell in row if cell.strip()]
        if not values:
            continue
        message = values[-1]
        speaker = values[-2] if len(values) >= 2 else ""
        timestamp = values[0] if values and re.search(r"\d{4}", values[0]) else ""
        if not is_self_record(speaker, {}, aliases, source_kind, args.assume_all_self):
            continue
        if should_skip_text(message, args.min_chars, args.max_chars):
            continue
        yield normalize_record(path, index, source_kind, speaker, timestamp, message, args.no_redact)


def parse_json(path: Path, source_kind: str, args: argparse.Namespace, aliases: set[str]) -> Iterable[dict]:
    text = read_text(path)
    if path.suffix.lower() == ".jsonl":
        items = []
        for line in text.splitlines():
            line = line.strip()
            if line:
                items.append(json.loads(line))
    else:
        payload = json.loads(text)
        items = payload if isinstance(payload, list) else payload.get("messages", payload.get("data", []))
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        message = pick_field(item, TEXT_FIELDS)
        speaker = pick_field(item, SPEAKER_FIELDS)
        timestamp = pick_field(item, TIME_FIELDS)
        if not is_self_record(speaker, item, aliases, source_kind, args.assume_all_self):
            continue
        if should_skip_text(message, args.min_chars, args.max_chars):
            continue
        yield normalize_record(path, index, source_kind, speaker, timestamp, message, args.no_redact)


def match_text_header(line: str) -> dict | None:
    for pattern in TEXT_HEADER_PATTERNS:
        match = pattern.match(line.strip())
        if match:
            return match.groupdict(default="")
    return None


def parse_text(path: Path, source_kind: str, args: argparse.Namespace, aliases: set[str]) -> Iterable[dict]:
    lines = read_text(path).splitlines()
    current: dict | None = None

    def emit(record: dict | None) -> dict | None:
        if not record:
            return None
        message = "\n".join(record["parts"]).strip()
        speaker = record.get("speaker", "")
        if not is_self_record(speaker, {}, aliases, source_kind, args.assume_all_self):
            return None
        if should_skip_text(message, args.min_chars, args.max_chars):
            return None
        return normalize_record(
            path,
            record["line_no"],
            source_kind,
            speaker,
            record.get("timestamp", ""),
            message,
            args.no_redact,
        )

    for line_no, line in enumerate(lines, start=1):
        header = match_text_header(line)
        if header:
            previous = emit(current)
            if previous:
                yield previous
            current = {
                "line_no": line_no,
                "timestamp": header.get("timestamp", ""),
                "speaker": header.get("speaker", "").strip(),
                "parts": [header.get("text", "")],
            }
            continue
        if current:
            current["parts"].append(line)
        elif args.assume_all_self:
            if should_skip_text(line, args.min_chars, args.max_chars):
                continue
            yield normalize_record(path, line_no, source_kind, "", "", line, args.no_redact)

    previous = emit(current)
    if previous:
        yield previous


def parse_file(path: Path, args: argparse.Namespace, aliases: set[str]) -> Iterable[dict]:
    source_kind = normalize_source_kind(path, args.source_kind)
    suffix = path.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        yield from parse_text(path, source_kind, args, aliases)
    elif suffix in CSV_SUFFIXES:
        yield from parse_csv(path, source_kind, args, aliases)
    elif suffix in JSON_SUFFIXES:
        yield from parse_json(path, source_kind, args, aliases)


def main() -> int:
    args = parse_args()
    aliases = split_aliases(args.speaker)
    files = list(iter_input_files(args.input))
    if not files:
        print("No supported input files found.", file=sys.stderr)
        return 1

    records = []
    for path in files:
        try:
            records.extend(parse_file(path, args, aliases))
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] Failed to parse {path}: {exc}", file=sys.stderr)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"Wrote {len(records)} records from {len(files)} files to {output}")
    return 0 if records else 2


if __name__ == "__main__":
    raise SystemExit(main())

