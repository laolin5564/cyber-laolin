#!/usr/bin/env python3
"""Run the full cyber-laolin private distillation pipeline."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WECHAT_DIR = os.environ.get("CYBER_LAOLIN_WECHAT_DIR", "~/wechat-decrypt")
DEFAULT_COLLECTOR_DB = os.environ.get("CYBER_LAOLIN_COLLECTOR_DB", f"{DEFAULT_WECHAT_DIR}/collector.db")
DEFAULT_SNS_DB = os.environ.get("CYBER_LAOLIN_SNS_DB", f"{DEFAULT_WECHAT_DIR}/decrypted/sns/sns.db")
DEFAULT_INSTALL_DIR = os.environ.get("CYBER_LAOLIN_INSTALL_DIR", "~/.codex/skills/cyber-laolin")
PRIVATE_FILENAMES = {
    "self_messages.jsonl",
    "style_evidence.md",
    "style_evidence.json",
    "semantic_distillation.md",
    "style_profile_v1.md",
    "corpus_review.md",
    "review_pack.md",
    "calibration_feedback.md",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collector-db", default=DEFAULT_COLLECTOR_DB)
    parser.add_argument("--sns-db", default=DEFAULT_SNS_DB)
    parser.add_argument("--wechat-dir", default=DEFAULT_WECHAT_DIR)
    parser.add_argument("--processed-dir", default="data/processed")
    parser.add_argument("--skill-dir", default="skills/cyber-laolin")
    parser.add_argument("--install-dir", default=DEFAULT_INSTALL_DIR)
    parser.add_argument("--skip-export", action="store_true", help="Reuse data/processed/self_messages.jsonl.")
    parser.add_argument("--no-install", action="store_true", help="Build and validate repo skill but do not install.")
    parser.add_argument("--manual-profile", help="Use a manually refined profile instead of generated semantic v1.")
    parser.add_argument(
        "--apply-review-feedback",
        action="store_true",
        help="Parse data/processed/review_pack.md marks and refresh aggregate calibration summary.",
    )
    return parser.parse_args()


def run(cmd: list[str]) -> None:
    print(f"$ {' '.join(cmd)}")
    subprocess.run(cmd, cwd=ROOT, check=True)


def resolve_path(raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


def command_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def frontmatter_check(skill_dir: Path) -> None:
    skill_md = skill_dir / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not match:
        raise RuntimeError(f"{skill_md} missing YAML frontmatter")
    data = yaml.safe_load(match.group(1))
    if not isinstance(data, dict):
        raise RuntimeError(f"{skill_md} frontmatter is not a map")
    name = data.get("name", "")
    description = data.get("description", "")
    if not isinstance(name, str) or not re.match(r"^[a-z0-9-]+$", name):
        raise RuntimeError("invalid skill name")
    if not isinstance(description, str) or not description.strip():
        raise RuntimeError("missing skill description")
    if len(description) > 1024:
        raise RuntimeError(f"skill description too long: {len(description)}")
    print("Frontmatter validation passed")


def assert_no_private_files(skill_dir: Path) -> None:
    found = sorted(str(path.relative_to(skill_dir)) for path in skill_dir.rglob("*") if path.is_file() and path.name in PRIVATE_FILENAMES)
    if found:
        joined = "\n".join(f"- {item}" for item in found)
        raise RuntimeError(f"private pipeline artifacts leaked into skill:\n{joined}")
    print("Private artifact check passed")


def install_skill(skill_dir: Path, install_dir: Path) -> None:
    if install_dir.exists():
        shutil.rmtree(install_dir)
    install_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(skill_dir, install_dir)
    print(f"Installed {skill_dir} -> {install_dir}")


def main() -> int:
    args = parse_args()
    skill_dir = resolve_path(args.skill_dir)
    install_dir = Path(args.install_dir).expanduser()
    processed = resolve_path(args.processed_dir)
    processed.mkdir(parents=True, exist_ok=True)

    self_messages = processed / "self_messages.jsonl"
    style_evidence = processed / "style_evidence.md"
    style_evidence_json = processed / "style_evidence.json"
    corpus_review = processed / "corpus_review.md"
    semantic_report = processed / "semantic_distillation.md"
    generated_profile = processed / "style_profile_v1.md"
    review_pack = processed / "review_pack.md"
    calibration_feedback = processed / "calibration_feedback.md"
    profile_for_skill = Path(args.manual_profile) if args.manual_profile else generated_profile

    if not args.skip_export:
        run(
            [
                sys.executable,
                "scripts/export_wechat_self.py",
                "--collector-db",
                args.collector_db,
                "--sns-db",
                args.sns_db,
                "--wechat-dir",
                args.wechat_dir,
                "--output",
                command_path(self_messages),
            ]
        )
    elif not self_messages.exists():
        raise RuntimeError(f"--skip-export used but {self_messages} does not exist")

    run(
        [
            sys.executable,
            "scripts/profile_corpus.py",
            "--input",
            command_path(self_messages),
            "--output",
            command_path(style_evidence),
            "--json-output",
            command_path(style_evidence_json),
        ]
    )
    run(
        [
            sys.executable,
            "scripts/corpus_review.py",
            "--input",
            command_path(self_messages),
            "--output",
            command_path(corpus_review),
            "--research-dir",
            command_path(skill_dir / "references" / "research"),
        ]
    )
    run(
        [
            sys.executable,
            "scripts/semantic_distill.py",
            "--input",
            command_path(self_messages),
            "--output",
            command_path(semantic_report),
            "--profile-output",
            command_path(generated_profile),
        ]
    )
    run(
        [
            sys.executable,
            "scripts/create_review_pack.py",
            "--input",
            command_path(self_messages),
            "--output",
            command_path(review_pack),
        ]
    )
    if args.apply_review_feedback:
        run(
            [
                sys.executable,
                "scripts/apply_review_feedback.py",
                "--review-pack",
                command_path(review_pack),
                "--output",
                command_path(calibration_feedback),
                "--skill-summary-output",
                command_path(skill_dir / "references" / "calibration_summary.md"),
            ]
        )
    run(
        [
            sys.executable,
            "scripts/refresh_skill_profile.py",
            "--evidence",
            command_path(style_evidence),
            "--manual-profile",
            command_path(profile_for_skill),
            "--skill-dir",
            command_path(skill_dir),
        ]
    )

    run([sys.executable, "scripts/privacy_check.py", command_path(skill_dir)])
    run([sys.executable, "scripts/style_quality_check.py", command_path(skill_dir)])
    run([sys.executable, "scripts/skill_behavior_check.py", command_path(skill_dir)])
    frontmatter_check(skill_dir)
    assert_no_private_files(skill_dir)

    if not args.no_install:
        install_skill(skill_dir, install_dir)
        run([sys.executable, "scripts/privacy_check.py", str(install_dir)])
        run([sys.executable, "scripts/style_quality_check.py", str(install_dir)])
        run([sys.executable, "scripts/skill_behavior_check.py", str(install_dir)])
        assert_no_private_files(install_dir)

    print("cyber-laolin build completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
