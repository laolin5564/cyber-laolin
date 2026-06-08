# Cyber Laolin

<p align="center">
  <strong>A privacy-first Codex skill for distilling personal judgment, communication rhythm, and delivery preferences.</strong>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a>
  ·
  <a href="#privacy-model">Privacy model</a>
  ·
  <a href="#project-structure">Project structure</a>
  ·
  <a href="#validation">Validation</a>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-blue">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-green">
  <img alt="Private data" src="https://img.shields.io/badge/private%20data-not%20committed-orange">
</p>

## What This Is

Cyber Laolin turns a private writing corpus into a Codex skill that can draft, review, and reason in a specific personal style.

The point is not to copy old messages. The point is to extract reusable patterns:

- how a person frames decisions
- how they explain technical and product tradeoffs
- how direct or detailed their replies should be
- where they draw privacy and evidence boundaries
- what kind of output they would reject as generic or too AI-like

The included skill lives in [`skills/cyber-laolin`](skills/cyber-laolin). It is designed for Chinese replies by default, but the pipeline is general enough to adapt to another private style profile.

## Why It Exists

Most "write in my style" prompts either overfit to examples or leak private context. This project treats personal style as a distillation problem:

1. collect only self-authored records
2. redact sensitive details before analysis
3. produce aggregate evidence
4. promote only repeatable patterns into the skill
5. validate that private artifacts never enter the installed skill

That makes the skill useful for real work while keeping raw messages out of Git and out of the runtime package.

## How It Works

```mermaid
flowchart LR
  A["Private corpus"] --> B["Redaction and self-message export"]
  B --> C["Style evidence digest"]
  C --> D["Semantic distillation"]
  D --> E["Skill references"]
  E --> F["Privacy and behavior checks"]
  F --> G["Installable Codex skill"]
```

The public repository contains the pipeline, tests, prompt templates, and a sanitized skill package. Private inputs and intermediate review packs stay under `data/processed/`, which is ignored by Git.

## Quick Start

Clone the repo:

```bash
git clone https://github.com/laolin5564/cyber-laolin.git
cd cyber-laolin
```

Create a Python environment if you want one:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pyyaml
```

Put your private source material in one of two places:

- exported WeChat-style SQLite data, configured with CLI flags or environment variables
- manually exported `.txt`, `.md`, `.csv`, `.json`, or `.jsonl` files under `data/raw/`

Manual corpus import:

```bash
python3 scripts/ingest_personal_corpus.py \
  --input data/raw \
  --output data/processed/manual_self_messages.jsonl \
  --speaker "your-name,your-alias"
```

Full private build:

```bash
python3 scripts/build_cyber_laolin.py \
  --collector-db "$CYBER_LAOLIN_COLLECTOR_DB" \
  --sns-db "$CYBER_LAOLIN_SNS_DB" \
  --wechat-dir "$CYBER_LAOLIN_WECHAT_DIR"
```

Build and validate without installing:

```bash
python3 scripts/build_cyber_laolin.py --no-install
```

## Using The Skill

After installation, invoke it explicitly:

```text
Use $cyber-laolin to draft this as a concise Chinese reply in Laolin's voice.
```

The skill is intentionally not implicit. It should only run when the user asks for this style or judgment mode.

Good use cases:

- concise private replies
- technical handoffs
- business-readable delivery recaps
- product critique
- public posts that should sound human rather than generic
- review prompts with clear evidence and pass criteria

## Privacy Model

Hard boundaries:

- raw messages are never copied into `skills/cyber-laolin`
- `data/raw/*` and `data/processed/*` are ignored by Git
- contact names, chatroom IDs, wxids, phone numbers, addresses, tokens, account IDs, and private operational details must not enter the skill
- public writing should generalize private specifics
- facts must come from current evidence, not from a style profile

The skill package may contain aggregate statistics and synthesized style guidance. It must not contain raw source messages or review snippets.

## Project Structure

```text
.
├── data/
│   ├── raw/                 # local-only private source files
│   └── processed/           # local-only generated artifacts
├── prompts/
│   └── distill_style_profile.md
├── scripts/
│   ├── export_wechat_self.py
│   ├── ingest_personal_corpus.py
│   ├── profile_corpus.py
│   ├── semantic_distill.py
│   ├── refresh_skill_profile.py
│   ├── privacy_check.py
│   ├── style_quality_check.py
│   └── skill_behavior_check.py
├── skills/
│   └── cyber-laolin/
│       ├── SKILL.md
│       ├── agents/openai.yaml
│       └── references/
└── tests/
    └── test_pipeline.py
```

## Validation

Run the full test suite:

```bash
python3 -m unittest discover -s tests
```

Run skill-level checks:

```bash
python3 scripts/privacy_check.py skills/cyber-laolin
python3 scripts/style_quality_check.py skills/cyber-laolin
python3 scripts/skill_behavior_check.py skills/cyber-laolin
```

Check which files Git would publish:

```bash
git ls-files --others --exclude-standard
git check-ignore -v data/processed/self_messages.jsonl
```

## Design Principles

- Distill style, not secrets.
- Prefer evidence over vibes.
- Promote repeatable patterns, not one-off quotes.
- Keep public skill files synthetic or aggregate-only.
- Mark unknown facts as pending instead of inventing context.
- Validate privacy before installation or publication.

## License

MIT. See [`LICENSE`](LICENSE).
