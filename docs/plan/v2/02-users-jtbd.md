# 02 — Users and jobs-to-be-done (agentic)

**Status:** v2 plan; builds on `../02-users-jtbd.md`

## 1. Primary user

A senior Israeli tech professional (or relocating/new-immigrant professional) who is serious about a small number of applications, values privacy, and wants an agent to do the search work without giving up control. They are comfortable running a local tool or asking a technical friend to install it.

**What changes with an agent:** they can delegate a goal, not just open a screen. "Find me backend roles in Tel Aviv, explain the top three, and tailor my CV for the one that fits best" should produce a trace, not a list.

## 2. Secondary users

- **New immigrant / relocator:** language and authorization constraints are first-class; the agent asks for missing facts instead of assuming.
- **Career switcher:** the agent investigates transferable evidence and names gaps honestly.
- **Technical privacy-minded user:** wants local state, a visible trace, and a provider they choose.

## 3. Anti-personas

Recruiters, mass appliers, template shoppers, enterprise career services, users who want a fully autonomous applier. Scout will refuse the last one.

## 4. Jobs-to-be-done

| When | I want to | So I can |
|---|---|---|
| I have a goal, not a query | ask Scout in plain language | delegate the search and get an explained result |
| I open the app in the morning | see the agent's brief and proposed actions | decide in 10 minutes |
| A role looks promising | ask "why this job?" and see evidence | judge fit honestly |
| I decide to apply | have the agent draft and validate the application | avoid fabrication and wasted time |
| The agent wants to export/send | approve the exact payload | stay in control |
| I have several applications | see next actions, deadlines, follow-ups | keep the search moving |
| I get an interview | get role-specific prep from my facts | walk in prepared |
| A source breaks | have the agent diagnose and propose a fix | recover without losing the search |
| I want to leave | export/delete everything | avoid lock-in |

## 5. Agent-specific expectations

- **Ask, don't assume.** Missing salary, authorization, language level, or notice period → `AskUserRail`, not a guess.
- **Explain, don't dump.** Show 3 reasons and 2 gaps first; full tool trace on demand.
- **Refuse, don't fake.** No evidence → say so. No approval → do not send.
- **Recover, don't die.** A failed source or model call produces a bounded error, a proposed fix, and a trace.
- **Respect the user's time.** Background runs have budgets; chat responses stream; no 20-tool fishing expedition for a simple question.

## 6. A day with Scout

**07:45.** The worker ran the `daily_brief` goal. Today shows: 6 new matches, 2 strong, one approval waiting, a follow-up due, an interview in three days. The agent's trace is one click away.

**07:50.** The user asks: "Why is Acme a 49?" Scout calls `get_job` and `explain_match`, shows the must-have gap (Kubernetes), the 93 potential, and the exact posting/CV quotes. The user corrects a false must-have; the agent re-runs the score with an audited override.

**08:00.** "Tailor my CV for Acme and draft a short letter." The agent calls `compose_document`, `validate_document`, `diff_document`, sees one `needs_review` claim, asks the user, and proposes an export approval. The user approves once; the agent writes the files and records hashes.

**08:10.** The user opens the ATS page, submits, and marks applied. The agent schedules a seven-day follow-up.

**18:30.** A reply arrives (optional IMAP). The worker associates it; the agent proposes a reply; the user edits and approves.

**Three days before the interview.** "Prepare me for the Acme technical screen." The agent builds questions from must-haves/gaps, STAR stories from real facts, sourced research notes, and questions to ask. It marks missing results instead of inventing them.

## 7. Assumptions to validate

- DeepSeek tool-calling is reliable enough for 10–15 tools with clear schemas.
- Users prefer a visible trace over a black-box answer.
- One approval per outbound action is acceptable; batch approvals are not required for v1.
- Background agent runs are worth the token cost for a daily brief and triage.
- Local-first plus a hosted DeepSeek call is an acceptable privacy trade-off when disclosed; a local model option is required later.
- The agent can be useful without web browsing; source tools and pasted URLs cover discovery.

## 8. What would make us stop

- The agent cannot reliably choose the right tool or ground claims with the chosen DeepSeek model after eval.
- HITL interrupts are so confusing that users approve blindly.
- Token cost per daily run makes the product impractical.
- Tool-calling latency makes chat unusable.
- Compliance cannot be enforced when the agent controls the loop.

Each has a mitigation in `16-roadmap-risks-open-questions.md`.
