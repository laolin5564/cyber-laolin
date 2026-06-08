#!/usr/bin/env python3
"""Export self-authored WeChat messages and Moments into normalized JSONL."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Iterable


DEFAULT_WECHAT_DIR = os.environ.get("CYBER_LAOLIN_WECHAT_DIR", "~/wechat-decrypt")
DEFAULT_COLLECTOR_DB = os.environ.get("CYBER_LAOLIN_COLLECTOR_DB", f"{DEFAULT_WECHAT_DIR}/collector.db")
DEFAULT_SNS_DB = os.environ.get("CYBER_LAOLIN_SNS_DB", f"{DEFAULT_WECHAT_DIR}/decrypted/sns/sns.db")
TZ_CN = timezone(timedelta(hours=8))

MEDIA_MARKERS = {
    "[图片]",
    "[表情]",
    "[语音]",
    "[视频]",
    "[文件]",
    "[位置]",
    "[链接]",
    "[转账]",
    "[红包]",
}

REDACTIONS = [
    (re.compile(r"(?i)\b(api[_-]?key|token|secret|password|passwd|pwd)\s*[:=]\s*[^,\s;]+"), r"\1=[SECRET]"),
    (re.compile(r"https?://[^\s]+"), "[URL]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+?86[-\s]?)?1[3-9]\d{9}(?!\d)"), "[PHONE]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[IP]"),
    (re.compile(r"\bwxid_[A-Za-z0-9_-]{5,}\b"), "[WXID]"),
    (re.compile(r"微信号[:：]?\s*[A-Za-z][-_A-Za-z0-9]{5,19}"), "微信号[WECHAT_ID]"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector-db", default=DEFAULT_COLLECTOR_DB)
    parser.add_argument("--sns-db", default=DEFAULT_SNS_DB)
    parser.add_argument("--wechat-dir", default=DEFAULT_WECHAT_DIR)
    parser.add_argument("--output", required=True)
    parser.add_argument("--self-wxid", default="auto", help="Use 'auto' to infer from local config.")
    parser.add_argument("--include-moments", action="store_true", default=True)
    parser.add_argument("--no-moments", action="store_false", dest="include_moments")
    parser.add_argument("--keep-raw", action="store_true", help="Store raw text next to redacted_text.")
    parser.add_argument("--min-chars", type=int, default=2)
    parser.add_argument("--max-chars", type=int, default=2000)
    parser.add_argument("--limit", type=int, default=0, help="Optional total output limit.")
    return parser.parse_args()


def redact(text: str) -> str:
    redacted = text
    for pattern, replacement in REDACTIONS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def stable_hash(value: str, length: int = 16) -> str:
    return hashlib.sha256(value.encode("utf-8", errors="ignore")).hexdigest()[:length]


def normalize_text(text: str) -> str:
    text = text.replace("\u200b", "").replace("\ufeff", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def strip_xml_payload(content: str) -> str:
    content = content.strip()
    if not content:
        return ""
    xml_starts = [idx for idx in (content.find("<?xml"), content.find("<msg"), content.find("<appmsg")) if idx >= 0]
    if xml_starts:
        prefix = content[: min(xml_starts)].strip()
        return prefix
    if content.startswith("<") and content.endswith(">"):
        return ""
    return content


def should_skip(text: str, min_chars: int, max_chars: int) -> bool:
    if len(text) < min_chars or len(text) > max_chars:
        return True
    if text in MEDIA_MARKERS:
        return True
    if text.startswith("<") and text.endswith(">"):
        return True
    if "撤回了一条消息" in text:
        return True
    return False


def iso_time(timestamp: int | None) -> str:
    if not timestamp:
        return ""
    try:
        return datetime.fromtimestamp(int(timestamp), tz=TZ_CN).isoformat()
    except (OSError, ValueError, OverflowError):
        return ""


def make_record(
    *,
    source_kind: str,
    source_file: str,
    source_table: str,
    timestamp: int | None,
    text: str,
    keep_raw: bool,
    meta: dict[str, str],
) -> dict:
    clean_text = normalize_text(text)
    redacted = redact(clean_text)
    seed = f"{source_kind}\x1f{timestamp or 0}\x1f{clean_text}\x1f{json.dumps(meta, sort_keys=True)}"
    record = {
        "id": stable_hash(seed),
        "source_kind": source_kind,
        "source_file": source_file,
        "source_table": source_table,
        "timestamp": timestamp or 0,
        "datetime": iso_time(timestamp),
        "redacted_text": redacted,
        "char_count": len(clean_text),
        "meta": meta,
    }
    if keep_raw:
        record["text"] = clean_text
    return record


def infer_self_wxid(wechat_dir: Path) -> str:
    candidates = [
        wechat_dir / "config.json",
        wechat_dir / "config.py",
        wechat_dir / "wechat_collector.py",
    ]
    patterns = [
        re.compile(r"SELF_WXID\s*=\s*['\"]([^'\"]+)['\"]"),
        re.compile(r"['\"]self_wxid['\"]\s*:\s*['\"]([^'\"]+)['\"]", re.I),
        re.compile(r"self_wxid\s*=\s*['\"]([^'\"]+)['\"]", re.I),
    ]
    for path in candidates:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = match.group(1).strip()
                if value:
                    return value
    return ""


def export_collector_messages(args: argparse.Namespace) -> Iterable[dict]:
    db_path = Path(args.collector_db).expanduser()
    if not db_path.exists():
        print(f"[WARN] collector db not found: {db_path}", file=sys.stderr)
        return
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        query = """
            SELECT id, chatroom_id, sender, content, msg_time, local_id, msg_type
            FROM messages
            WHERE sender = '__self__'
              AND content IS NOT NULL
              AND content != ''
              AND msg_type NOT IN (3, 47)
            ORDER BY msg_time ASC, id ASC
        """
        for row in con.execute(query):
            text = normalize_text(strip_xml_payload(str(row["content"] or "")))
            if should_skip(text, args.min_chars, args.max_chars):
                continue
            chatroom_id = str(row["chatroom_id"] or "")
            scene = "group_chat" if "@chatroom" in chatroom_id else "direct_chat"
            yield make_record(
                source_kind="wechat_message",
                source_file=str(db_path),
                source_table="messages",
                timestamp=int(row["msg_time"] or 0),
                text=text,
                keep_raw=args.keep_raw,
                meta={
                    "scene": scene,
                    "chat_hash": stable_hash(chatroom_id, 12),
                    "local_id_hash": stable_hash(str(row["local_id"] or row["id"] or ""), 12),
                    "msg_type": str(row["msg_type"] or ""),
                },
            )
    finally:
        con.close()


def xml_text(root: ET.Element, tag: str) -> str:
    found = root.find(f".//{tag}")
    return found.text.strip() if found is not None and found.text else ""


def parse_moment_text(content: str) -> str:
    if not content:
        return ""
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        match = re.search(r"<contentDesc>(.*?)</contentDesc>", content, re.S)
        if match:
            return normalize_text(re.sub(r"<[^>]+>", " ", match.group(1)))
        return ""
    parts = [
        xml_text(root, "contentDesc"),
        xml_text(root, "description"),
        xml_text(root, "content"),
    ]
    seen: set[str] = set()
    clean_parts = []
    for part in parts:
        part = normalize_text(part)
        if part and part not in seen:
            seen.add(part)
            clean_parts.append(part)
    return " ".join(clean_parts)


def export_moments(args: argparse.Namespace, self_wxid: str) -> Iterable[dict]:
    db_path = Path(args.sns_db).expanduser()
    if not db_path.exists():
        print(f"[WARN] sns db not found: {db_path}", file=sys.stderr)
        return
    if not self_wxid:
        print("[WARN] self_wxid not found; skipping Moments export", file=sys.stderr)
        return
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        query = """
            SELECT tid, user_name, content
            FROM SnsTimeLine
            WHERE user_name = ?
              AND content IS NOT NULL
              AND content != ''
            ORDER BY tid ASC
        """
        for row in con.execute(query, (self_wxid,)):
            text = parse_moment_text(str(row["content"] or ""))
            if should_skip(text, args.min_chars, args.max_chars):
                continue
            yield make_record(
                source_kind="wechat_moment",
                source_file=str(db_path),
                source_table="SnsTimeLine",
                timestamp=0,
                text=text,
                keep_raw=args.keep_raw,
                meta={"scene": "moments", "tid_hash": stable_hash(str(row["tid"]), 12)},
            )
    finally:
        con.close()


def main() -> int:
    args = parse_args()
    self_wxid = "" if args.self_wxid == "" else args.self_wxid
    if args.self_wxid == "auto":
        self_wxid = infer_self_wxid(Path(args.wechat_dir).expanduser())

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    seen: set[str] = set()
    counts: dict[str, int] = {}
    written = 0
    with output.open("w", encoding="utf-8") as handle:
        iterators = [export_collector_messages(args)]
        if args.include_moments:
            iterators.append(export_moments(args, self_wxid))
        for iterator in iterators:
            for record in iterator:
                dedupe_key = f"{record['source_kind']}\x1f{record.get('timestamp', 0)}\x1f{record['redacted_text']}"
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                counts[record["source_kind"]] = counts.get(record["source_kind"], 0) + 1
                written += 1
                if args.limit and written >= args.limit:
                    break
            if args.limit and written >= args.limit:
                break

    print(f"Wrote {written} records to {output}")
    for source_kind, count in sorted(counts.items()):
        print(f"{source_kind}: {count}")
    if args.include_moments and not self_wxid:
        print("Moments: skipped because self_wxid was not found")
    return 0 if written else 2


if __name__ == "__main__":
    raise SystemExit(main())
