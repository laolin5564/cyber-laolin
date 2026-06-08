# 赛博老林

把老林自己的微信聊天记录、本人发言和朋友圈内容蒸馏成一个私有 Codex skill。

这个仓库只保存流程、脚本和 skill 外壳。原始数据与中间产物默认不进入 git。

## 核心目标

最终产物不是“复读聊天记录”，而是一个能运行的 `cyber-laolin` skill：

- 用老林的判断框架审视问题
- 用老林的表达节奏起草回复、朋友圈、复盘和交付说明
- 保留隐私边界，不把聊天对象和原始语料暴露给 skill 使用者
- 遇到事实问题先查当前证据，不把个人风格当事实来源

## 数据入口

优先使用本机已经解密和标准化过的微信采集结果：

```bash
python3 scripts/export_wechat_self.py \
  --collector-db /Users/laolin/wechat-decrypt/collector.db \
  --sns-db /Users/laolin/wechat-decrypt/decrypted/sns/sns.db \
  --wechat-dir /Users/laolin/wechat-decrypt \
  --output data/processed/self_messages.jsonl
```

这个脚本默认：

- 只导出 `sender='__self__'` 的本人发言
- 尝试从本机配置推断 `self_wxid` 后导出本人朋友圈
- 默认只写 `redacted_text`，不保留原文
- 输出只落在 `data/processed/`，该目录被 git 忽略

也可以把手工导出的聊天文本、朋友圈文本或 CSV/JSON 文件放到 `data/raw/`，再用：

```bash
python3 scripts/ingest_personal_corpus.py \
  --input data/raw \
  --output data/processed/manual_self_messages.jsonl \
  --speaker "老林,laolin,你的微信昵称"
```

## 蒸馏流程

一键刷新、验证并安装到 Codex：

```bash
python3 scripts/build_cyber_laolin.py
```

这会额外生成一个私有人工校准包：

```text
data/processed/review_pack.md
```

它只用于本地人工 review，不能复制进 skill。

你可以在 `Review` 列填写：

- `keep`
- `wrong-label`
- `not-me`
- `public-risk`

然后生成校准报告：

```bash
python3 scripts/apply_review_feedback.py \
  --review-pack data/processed/review_pack.md \
  --output data/processed/calibration_feedback.md \
  --skill-summary-output skills/cyber-laolin/references/calibration_summary.md
```

其中 `calibration_feedback.md` 是私有详细聚合报告，保留在 `data/processed/`；`calibration_summary.md` 是 skill-safe 的聚合摘要，不包含原句。

只想在一键流程里解析已标注的 review pack：

```bash
python3 scripts/build_cyber_laolin.py --apply-review-feedback
```

只构建和验证，不安装：

```bash
python3 scripts/build_cyber_laolin.py --no-install
```

复用已有导出数据构建：

```bash
python3 scripts/build_cyber_laolin.py --skip-export --apply-review-feedback
```

跑合成数据回归测试：

```bash
python3 -m unittest discover -s tests
```

下面是拆开的手工流程。

1. 生成脱敏证据摘要：

```bash
python3 scripts/profile_corpus.py \
  --input data/processed/self_messages.jsonl \
  --output data/processed/style_evidence.md \
  --json-output data/processed/style_evidence.json
```

2. 生成私有语料 review：

```bash
python3 scripts/corpus_review.py \
  --input data/processed/self_messages.jsonl \
  --output data/processed/corpus_review.md
```

3. 生成第二轮语义蒸馏 profile：

```bash
python3 scripts/semantic_distill.py \
  --input data/processed/self_messages.jsonl \
  --output data/processed/semantic_distillation.md \
  --profile-output data/processed/style_profile_v1.md
```

4. 如果要人工/模型精炼，用 `prompts/distill_style_profile.md`、`data/processed/style_evidence.md` 和 `data/processed/semantic_distillation.md` 生成：

```text
data/processed/style_profile.md
```

如果不做人工精炼，可以直接使用 `data/processed/style_profile_v1.md`。

5. 刷新 skill 引用资料：

```bash
python3 scripts/refresh_skill_profile.py \
  --evidence data/processed/style_evidence.md \
  --manual-profile data/processed/style_profile_v1.md \
  --skill-dir skills/cyber-laolin
```

6. 验证 skill：

```bash
python3 scripts/privacy_check.py skills/cyber-laolin
python3 scripts/style_quality_check.py skills/cyber-laolin
python3 scripts/skill_behavior_check.py skills/cyber-laolin
python3 /Users/laolin/.codex/skills/.system/skill-creator/scripts/quick_validate.py \
  skills/cyber-laolin
```

## 原则

- 只蒸馏表达方式、判断框架、偏好和工作流，不蒸馏聊天对象隐私。
- 原始微信数据库、联系人库、附件、图片、语音、视频不进入仓库。
- 原始聊天记录不直接进入 `SKILL.md` 或 skill references。
- 先脱敏、再摘要、再归纳；手机号、微信号、账号、地址、密钥、带 token 的链接不得进入 skill。
- 任何“老林式结论”必须能追溯到本地摘要证据；证据不足就标 `待确认`。

## 安装边界

`scripts/build_cyber_laolin.py` 只安装 `skills/cyber-laolin`，不会安装 `data/processed`。

安装前后会检查这些私有产物没有进入 skill：

- `self_messages.jsonl`
- `style_evidence.md`
- `style_evidence.json`
- `semantic_distillation.md`
- `style_profile_v1.md`
- `corpus_review.md`
- `review_pack.md`
- `calibration_feedback.md`

## 已验证状态

- 当前真实语料导出数量：12005 条本人内容
- 微信本人发言：11889 条
- 本人朋友圈：116 条
- 已安装到：`/Users/laolin/.codex/skills/cyber-laolin`
- 已通过：编译、单测、隐私检查、结构检查、行为检查、安装目录私有产物检查
