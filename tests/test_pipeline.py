from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def run_cmd(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=False)


def create_collector_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY,
            chatroom_id TEXT NOT NULL,
            sender TEXT,
            content TEXT,
            msg_time INTEGER,
            local_id TEXT,
            msg_type INTEGER DEFAULT 1
        )
        """
    )
    rows = [
        ("friend_wxid", "__self__", "直接先看真实数据，手机号 13800138000", 1710000000, "1", 1),
        ("room@chatroom", "__self__", "这个页面的问题不是文案，是用户看不到下一步 https://example.com/a?token=abc", 1710000100, "2", 1),
        ("friend_wxid", "someone", "这不是本人消息，不应该进入语料", 1710000200, "3", 1),
        ("room@chatroom", "__self__", "[图片]", 1710000300, "4", 3),
        ("friend_wxid", "__self__", "wxid_abcd12345 这个也要脱敏", 1710000400, "5", 1),
    ]
    conn.executemany(
        "INSERT INTO messages(chatroom_id, sender, content, msg_time, local_id, msg_type) VALUES(?,?,?,?,?,?)",
        rows,
    )
    conn.commit()
    conn.close()


def create_sns_db(path: Path, self_wxid: str) -> None:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE SnsTimeLine (tid INTEGER PRIMARY KEY, user_name TEXT, content TEXT)")
    self_xml = """
    <TimelineObject>
      <contentDesc>朋友圈也要具体一点，别写得太 AI。</contentDesc>
      <createTime>1710000500</createTime>
    </TimelineObject>
    """
    other_xml = """
    <TimelineObject>
      <contentDesc>别人朋友圈不应该进入。</contentDesc>
    </TimelineObject>
    """
    conn.execute("INSERT INTO SnsTimeLine(tid, user_name, content) VALUES(?,?,?)", (1, self_wxid, self_xml))
    conn.execute("INSERT INTO SnsTimeLine(tid, user_name, content) VALUES(?,?,?)", (2, "wxid_other", other_xml))
    conn.commit()
    conn.close()


class CyberLaolinPipelineTest(unittest.TestCase):
    def test_full_build_with_synthetic_wechat_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_raw:
            tmp = Path(tmp_raw)
            collector_db = tmp / "collector.db"
            sns_db = tmp / "sns.db"
            wechat_dir = tmp / "wechat"
            processed_dir = tmp / "processed"
            skill_dir = tmp / "skill"
            install_dir = tmp / "installed-skill"
            self_wxid = "wxid_selftest"

            wechat_dir.mkdir()
            (wechat_dir / "config.json").write_text(json.dumps({"self_wxid": self_wxid}), encoding="utf-8")
            create_collector_db(collector_db)
            create_sns_db(sns_db, self_wxid)
            shutil.copytree(ROOT / "skills" / "cyber-laolin", skill_dir)

            result = run_cmd(
                [
                    PYTHON,
                    "scripts/build_cyber_laolin.py",
                    "--collector-db",
                    str(collector_db),
                    "--sns-db",
                    str(sns_db),
                    "--wechat-dir",
                    str(wechat_dir),
                    "--processed-dir",
                    str(processed_dir),
                    "--skill-dir",
                    str(skill_dir),
                    "--install-dir",
                    str(install_dir),
                ]
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            records = [
                json.loads(line)
                for line in (processed_dir / "self_messages.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(records), 4)
            self.assertTrue(all("text" not in record for record in records))
            redacted_text = "\n".join(record["redacted_text"] for record in records)
            self.assertIn("[PHONE]", redacted_text)
            self.assertIn("[URL]", redacted_text)
            self.assertIn("[WXID]", redacted_text)
            self.assertNotIn("13800138000", redacted_text)
            self.assertNotIn("token=abc", redacted_text)
            self.assertNotIn("别人朋友圈", redacted_text)
            self.assertTrue((processed_dir / "review_pack.md").exists())
            review_pack = (processed_dir / "review_pack.md").read_text(encoding="utf-8")
            self.assertIn("[PHONE]", review_pack)
            self.assertNotIn("13800138000", review_pack)

            installed_profile = install_dir / "references" / "style_profile.md"
            self.assertTrue(installed_profile.exists())
            self.assertIn("PROFILE_STATUS: semantic-v1", installed_profile.read_text(encoding="utf-8"))
            private_names = {
                "self_messages.jsonl",
                "style_evidence.md",
                "style_evidence.json",
                "semantic_distillation.md",
                "style_profile_v1.md",
                "corpus_review.md",
                "review_pack.md",
            }
            leaked = [path for path in install_dir.rglob("*") if path.is_file() and path.name in private_names]
            self.assertEqual(leaked, [])

    def test_privacy_check_rejects_obvious_secret_material(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_raw:
            tmp = Path(tmp_raw)
            leak = tmp / "leak.md"
            leak.write_text("手机号 13800138000 token=abc123", encoding="utf-8")
            result = run_cmd([PYTHON, "scripts/privacy_check.py", str(leak)])
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Privacy check failed", result.stdout)

    def test_apply_review_feedback_outputs_aggregate_only_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_raw:
            tmp = Path(tmp_raw)
            pack = tmp / "review_pack.md"
            feedback = tmp / "calibration_feedback.md"
            summary = tmp / "calibration_summary.md"
            pack.write_text(
                "\n".join(
                    [
                        "# Cyber Laolin Private Review Pack",
                        "",
                        "## direct_chat / direct_action",
                        "",
                        "| Review | ID | Date | Snippet |",
                        "| --- | --- | --- | --- |",
                        "| keep | `abc` | 2026-01-01 | 直接先看 [PHONE] |",
                        "| public-risk | `def` | 2026-01-02 | 这句不应该公开 |",
                        "",
                        "## group_chat / wrong_label",
                        "",
                        "| Review | ID | Date | Snippet |",
                        "| --- | --- | --- | --- |",
                        "| wrong-label | `ghi` | 2026-01-03 | 这个标签不对 |",
                    ]
                ),
                encoding="utf-8",
            )
            result = run_cmd(
                [
                    PYTHON,
                    "scripts/apply_review_feedback.py",
                    "--review-pack",
                    str(pack),
                    "--output",
                    str(feedback),
                    "--skill-summary-output",
                    str(summary),
                ]
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("public-risk: 1", feedback.read_text(encoding="utf-8"))
            summary_text = summary.read_text(encoding="utf-8")
            self.assertIn("reviewed: 3", summary_text)
            self.assertIn("## Reviewed Buckets", summary_text)
            self.assertIn("| direct_chat | direct_action | 1 | 0 | 0 | 1 | keep signal |", summary_text)
            self.assertIn("| group_chat | wrong_label | 0 | 1 | 0 | 0 | adjust label rules |", summary_text)
            self.assertNotIn("直接先看", summary_text)
            self.assertNotIn("这句不应该公开", summary_text)


if __name__ == "__main__":
    unittest.main()
