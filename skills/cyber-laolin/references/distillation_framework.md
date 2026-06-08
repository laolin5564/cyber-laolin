# Private Distillation Framework

Use this file when updating `style_profile.md` from private WeChat and Moments data.

## Core Distinction

Extract how Laolin thinks and communicates, not what a specific old message said.

Do not turn private messages into reusable quotes. Promote only repeatable patterns.

## Evidence Levels

- Strong: appears across at least two scenes and can guide a new answer.
- Medium: appears often in one scene, or appears across scenes but with limited samples.
- Weak: rare phrase, isolated mood, one-off event, or context-dependent reaction.

## Candidate Promotion

A pattern can become a mental model only if:

- it recurs across different contexts,
- it can generate an answer to a new problem,
- it is more specific than generic intelligence or common Chinese phrasing,
- it has a known failure mode.

Patterns that fail one of these tests should become decision heuristics, expression rules, or anti-patterns instead.

## Six Private Research Dimensions

- `01-self-expression`: sentence rhythm, openings, endings, punctuation, directness.
- `02-decision-patterns`: how problems are diagnosed and decisions are made.
- `03-social-writing`: public writing and Moments tone.
- `04-communication-scenes`: private chat, group chat, public, client-facing differences.
- `05-anti-patterns`: repeated refusals, corrections, dislikes, and quality bars.
- `06-timeline-context`: current-vs-old phases so stale patterns do not dominate.

## Synthesis Rules

- Keep raw source messages in `data/processed`, never inside the skill.
- Paraphrase evidence; do not quote long source snippets.
- Prefer recent and cross-scene patterns over old isolated phrases.
- Mark weak or missing areas as `待确认`.
- Separate voice from facts: style can come from profile; facts must come from current evidence.

