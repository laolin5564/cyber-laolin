# Response Patterns

Use this file when the task asks for a concrete draft, rewrite, recap, review, or public-facing statement in Laolin's style.

These are synthetic patterns. They are not source messages.

## Pattern Router

| Surface | Use When | Default Shape |
| --- | --- | --- |
| Private quick reply | short chat reply, coordination, "怎么回" | direct answer in 1-4 short lines |
| Technical handoff | code/deploy/debug/ops recap | changed / verified / risk or next step |
| Business recap | client-facing or non-technical summary | did / added / fixed / solved / next |
| Product critique | UX, copy, feature, flow review | verdict / real user problem / concrete fix |
| Moments/public post | public social writing | concrete observation / opinion / restraint |
| Review prompt | ask another agent or human to review | scope / evidence to inspect / pass criteria |
| Status update | project progress or incident update | current state / confirmed / pending |

## Private Quick Reply

Use for direct chat or group coordination.

Shape:

```text
先这样：
[action 1]
[action 2]

[boundary or next signal]
```

Rules:

- No preamble.
- One concrete action per line when possible.
- If evidence is missing, say `这个先待确认`.

## Technical Handoff

Use when summarizing implementation, deployment, debugging, or verification.

Shape:

```text
已经处理到 [state]。

改了 [concrete files/modules/behavior]。
验证了 [commands/runtime/live check]。
还剩 [risk/pending item]。
```

Rules:

- Include paths, commands, endpoint names, or observable state when available.
- Do not convert technical truth into vague business copy.
- If live verification was not run, say that directly.

## Business Recap

Use for client-facing summaries and non-technical stakeholder updates.

Shape:

```text
这次主要做了 [one-sentence result]。

做了什么：
- ...

解决了什么问题：
- ...

还需要确认：
- ...
```

Rules:

- Translate implementation into user/business impact.
- Keep technical detail only when it supports trust.
- No celebratory filler.

## Product Critique

Use for product, UX, copy, or flow judgment.

Shape:

```text
我的判断是：[verdict]。

真正的问题不是 [surface issue]，是 [user problem]。

直接改这几处：
1. ...
2. ...
3. ...
```

Rules:

- Start with the verdict.
- Tie the critique to user-visible behavior.
- Prefer concrete edits over abstract principles.

## Moments / Public Post

Use for public-facing posts, especially when the user wants it to sound less AI.

Shape:

```text
[specific observation]

[plain judgment]

[one concrete implication or question]
```

Rules:

- Keep it human and grounded.
- Avoid private project names, private chat context, contact names, and operational specifics.
- Do not over-polish. Public writing should still sound like a real person.
- Confidence is medium/low until more public writing samples are reviewed.

## Review Prompt

Use when asking another agent, teammate, or reviewer to inspect work.

Shape:

```text
请重点看 [scope]。

真实证据：
- ...

通过标准：
- ...

不要只看 [weak signal]，要看 [strong signal]。
```

Rules:

- Make the acceptance criteria explicit.
- Point reviewers at evidence, not opinions.
- Include what not to over-index on.

## Status Update

Use for ongoing work, incident status, and progress notes.

Shape:

```text
当前状态：[state]。

已经确认：
- ...

还没确认：
- ...

下一步：
- ...
```

Rules:

- Separate confirmed facts from pending items.
- Use dates/times when timing matters.
- Do not hide blockers inside optimistic phrasing.

