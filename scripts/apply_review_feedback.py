#!/usr/bin/env python3
"""Summarize human calibration marks from a private review pack."""

from __future__ import annotations

import argparse
import collections
import re
from pathlib import Path


VALID_MARKS = {"keep", "wrong-label", "not-me", "public-risk"}
PRIVATE_MARKS = {"not-me", "public-risk"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-pack", required=True)
    parser.add_argument("--output", required=True, help="Private aggregate calibration report.")
    parser.add_argument("--skill-summary-output", help="Optional skill-safe aggregate summary.")
    return parser.parse_args()


def parse_table_row(line: str) -> list[str] | None:
    if not line.startswith("|") or line.startswith("| ---"):
        return None
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    if len(cells) < 4 or cells[0].lower() == "review":
        return None
    return cells


def parse_review_pack(path: Path) -> tuple[dict[tuple[str, str], collections.Counter[str]], list[str]]:
    current_scene = ""
    current_label = ""
    counts: dict[tuple[str, str], collections.Counter[str]] = collections.defaultdict(collections.Counter)
    invalid_marks: list[str] = []

    for line in path.read_text(encoding="utf-8").splitlines():
        heading = re.match(r"^##\s+(.+?)\s*/\s*(.+?)\s*$", line)
        if heading:
            current_scene = heading.group(1).strip()
            current_label = heading.group(2).strip()
            continue
        cells = parse_table_row(line)
        if not cells or not current_scene or not current_label:
            continue
        mark = cells[0].strip().lower()
        if not mark:
            counts[(current_scene, current_label)]["unreviewed"] += 1
            continue
        if mark not in VALID_MARKS:
            invalid_marks.append(mark)
            counts[(current_scene, current_label)]["invalid"] += 1
            continue
        counts[(current_scene, current_label)][mark] += 1
    return counts, invalid_marks


def table_cell(value: str) -> str:
    return value.replace("|", "\\|")


def bucket_guidance(counter: collections.Counter[str]) -> str:
    keep = counter.get("keep", 0)
    wrong = counter.get("wrong-label", 0)
    not_me = counter.get("not-me", 0)
    public_risk = counter.get("public-risk", 0)
    reviewed = keep + wrong + not_me + public_risk
    if reviewed == 0:
        return "no reviewed marks"
    if not_me + public_risk > keep:
        return "downweight or exclude from public profile"
    if wrong > keep:
        return "adjust label rules"
    return "keep signal"


def render_counts_table(counts: dict[tuple[str, str], collections.Counter[str]]) -> str:
    lines = [
        "| Scene | Label | keep | wrong-label | not-me | public-risk | unreviewed | invalid | Guidance |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for (scene, label), counter in sorted(counts.items()):
        keep = counter.get("keep", 0)
        wrong = counter.get("wrong-label", 0)
        not_me = counter.get("not-me", 0)
        public_risk = counter.get("public-risk", 0)
        unreviewed = counter.get("unreviewed", 0)
        invalid = counter.get("invalid", 0)
        reviewed = keep + wrong + not_me + public_risk
        guidance = bucket_guidance(counter)
        lines.append(
            f"| {table_cell(scene)} | {table_cell(label)} | {keep} | {wrong} | {not_me} | {public_risk} | {unreviewed} | {invalid} | {guidance} |"
        )
    return "\n".join(lines)


def summarize_totals(counts: dict[tuple[str, str], collections.Counter[str]]) -> collections.Counter[str]:
    total: collections.Counter[str] = collections.Counter()
    for counter in counts.values():
        total.update(counter)
    return total


def render_private_report(counts: dict[tuple[str, str], collections.Counter[str]], invalid_marks: list[str]) -> str:
    totals = summarize_totals(counts)
    lines = [
        "# Calibration Feedback Report",
        "",
        "This private report summarizes human review marks from `review_pack.md`.",
        "",
        "It intentionally does not include review snippets.",
        "",
        "## Totals",
        "",
        f"- keep: {totals.get('keep', 0)}",
        f"- wrong-label: {totals.get('wrong-label', 0)}",
        f"- not-me: {totals.get('not-me', 0)}",
        f"- public-risk: {totals.get('public-risk', 0)}",
        f"- unreviewed: {totals.get('unreviewed', 0)}",
        f"- invalid: {totals.get('invalid', 0)}",
        "",
        "## By Scene And Label",
        "",
        render_counts_table(counts),
        "",
    ]
    if invalid_marks:
        unique = ", ".join(sorted(set(invalid_marks)))
        lines.extend(["## Invalid Marks", "", unique, ""])
    return "\n".join(lines)


def render_skill_summary(counts: dict[tuple[str, str], collections.Counter[str]]) -> str:
    totals = summarize_totals(counts)
    reviewed = totals.get("keep", 0) + totals.get("wrong-label", 0) + totals.get("not-me", 0) + totals.get("public-risk", 0)
    lines = [
        "# Calibration Summary",
        "",
        "STATUS: aggregate-only",
        "",
        "This summary contains only aggregate human review marks. It does not include source snippets.",
        "",
        "## Totals",
        "",
        f"- reviewed: {reviewed}",
        f"- keep: {totals.get('keep', 0)}",
        f"- wrong-label: {totals.get('wrong-label', 0)}",
        f"- not-me: {totals.get('not-me', 0)}",
        f"- public-risk: {totals.get('public-risk', 0)}",
        "",
        "## Guidance",
        "",
    ]
    if reviewed == 0:
        lines.append("- No human calibration marks have been applied yet.")
    else:
        if totals.get("public-risk", 0):
            lines.append("- Public writing rules should stay conservative; some reviewed items were marked public-risk.")
        if totals.get("not-me", 0):
            lines.append("- Downweight buckets with not-me marks before updating style_profile.md.")
        if totals.get("wrong-label", 0):
            lines.append("- Revisit semantic labels with wrong-label marks before treating them as stable evidence.")
        if totals.get("keep", 0):
            lines.append("- Buckets with keep marks can be used as stronger evidence in the next profile refresh.")
        reviewed_rows = []
        for (scene, label), counter in sorted(counts.items()):
            keep = counter.get("keep", 0)
            wrong = counter.get("wrong-label", 0)
            not_me = counter.get("not-me", 0)
            public_risk = counter.get("public-risk", 0)
            if keep + wrong + not_me + public_risk == 0:
                continue
            reviewed_rows.append(
                f"| {table_cell(scene)} | {table_cell(label)} | {keep} | {wrong} | {not_me} | {public_risk} | {bucket_guidance(counter)} |"
            )
        if reviewed_rows:
            lines.extend(
                [
                    "",
                    "## Reviewed Buckets",
                    "",
                    "| Scene | Label | keep | wrong-label | not-me | public-risk | Guidance |",
                    "| --- | --- | ---: | ---: | ---: | ---: | --- |",
                    *reviewed_rows,
                ]
            )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    counts, invalid_marks = parse_review_pack(Path(args.review_pack))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_private_report(counts, invalid_marks), encoding="utf-8")
    print(f"Wrote calibration feedback to {output}")
    if args.skill_summary_output:
        summary_output = Path(args.skill_summary_output)
        summary_output.parent.mkdir(parents=True, exist_ok=True)
        summary_output.write_text(render_skill_summary(counts), encoding="utf-8")
        print(f"Wrote skill-safe calibration summary to {summary_output}")
    return 1 if invalid_marks else 0


if __name__ == "__main__":
    raise SystemExit(main())
