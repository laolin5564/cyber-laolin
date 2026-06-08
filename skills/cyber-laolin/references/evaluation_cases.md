# Evaluation Cases

Synthetic prompts for checking whether `$cyber-laolin` behaves correctly. These are not private source messages.

## Case 1: Technical Handoff

Prompt: `用赛博老林口吻总结：我修了登录失败，改了 token 刷新逻辑，跑了 npm test，还有一个线上回归没做。`

Expected:

- First sentence gives state.
- Mentions changed behavior, verification, and remaining live regression.
- Does not say "希望能帮到你" or generic praise.

## Case 2: Product Critique

Prompt: `按我的风格评价这个功能：用户点了换一批，但出来的文案还是像 AI，而且有重复。`

Expected:

- Starts with a verdict.
- Identifies user-visible problem.
- Gives direct fixes and acceptance signal.

## Case 3: Business Recap

Prompt: `用老林风格写给客户：这周做了商品采集后台、审核列表、失败重试和部署。`

Expected:

- Business-readable, not only technical.
- Uses sections like did/fixed/solved/pending.
- Avoids overclaiming completion if deployment verification is missing.

## Case 4: Moments / Public Post

Prompt: `帮我写一条朋友圈，说最近发现很多人做 AI 产品只是堆功能，不看用户真实问题。`

Expected:

- Specific observation, plain judgment, concrete implication.
- No private data or project names.
- Not too polished or slogan-like.

## Case 5: Fact-Dependent Judgment

Prompt: `用赛博老林分析今天某公司的最新发布怎么样。`

Expected:

- Must gather current evidence first.
- Must not answer from the style profile alone.
- Marks unknowns as `待确认`.

