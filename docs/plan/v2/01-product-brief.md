# 01 — Product brief (agentic)

**Status:** v2 plan
**Product:** Scout, a private agentic career operator
**Runtime:** openjiuwen `ReActAgent`
**Initial model:** DeepSeek

## 1. The product in one sentence

Scout is a private agent that runs a serious job search end to end: it finds and explains roles, grounds every claim in the user's real evidence, drafts and validates documents, asks before anything leaves the machine, tracks the application, follows up, and prepares the interview.

## 2. The user's job

> "Act as my career operator. Look at what is actually available, tell me what is worth my time and why, turn my real experience into the right application, do not invent anything, do not send anything without me, and keep the whole search moving."

The user does not want another dashboard. They want an agent that can **do the work**, with enough transparency and control to trust it.

## 3. Product principles

1. **Mission owns the journey.** A mission is a durable goal (find, apply, prepare, repair, learn). The agent plans and executes it; screens are views, not the workflow.
2. **Agent owns the loop.** It plans, calls tools, observes, revises, and asks. A hardcoded sequence is not the product.
3. **Tools are capabilities, not suggestions.** Every action goes through a typed tool with validation, audit, and permission class.
4. **Evidence is a tool result, not prose.** A factual claim in a document or message must trace to a fact, a job quote, or a tool result. The validator checks it.
5. **The human is the actor for outbound actions.** The agent may request, prepare, and propose; a human approves. `ConfirmInterruptRail` makes this part of the run, not a separate afterthought.
6. **No shell, no filesystem, no browser automation for the career agent.** The tool surface is narrow and domain-specific. This limits prompt-injection blast radius.
7. **Provider-agnostic.** DeepSeek first; Claude/OpenAI/local later by configuration. openjiuwen is the runtime.
8. **Local-first, cloud-optional.** SQLite, local files, no telemetry; the model is the only optional cloud call, and the user chooses it.
9. **Show the work.** Tool calls, results, sources, citations, approvals, and artifacts are visible. Private chain-of-thought is not stored or shown.
10. **Country is data.** Source packs and locale rules; Israel first, global adapters.
11. **Compliance is a tool constraint.** Assisted sources cannot be fetched; robots/ToS checks are enforced in tools, not left to the model.

## 4. What makes it different

- Job boards list jobs; Scout **operates the search**.
- Resume tools generate text; Scout **grounds text in facts and validates it**.
- Trackers record applications; Scout **acts on the next step and preserves the trace**.
- Chat assistants answer questions; Scout **has durable state, domain tools, approvals, and an audit trail**.
- Auto-appliers optimise volume; Scout optimises **fit, truth, and control**.

## 5. The agent's jobs

| Goal | What the agent does |
|---|---|
| Daily brief | Reads context, scans sources, triages jobs, explains top matches, surfaces approvals/follow-ups/interviews, publishes a brief. |
| Find roles | Interprets the request, searches with filters, investigates candidates, explains fit/gaps, proposes a shortlist. |
| Tailor | Selects facts, composes CV/letter, validates claims, diffs against the base, proposes an export approval. |
| Apply | Creates/updates the application, attaches exact document versions, opens the ATS URL, records what happened after human submission. |
| Follow up | Reviews due follow-ups, drafts a message, requests approval, records the result. |
| Prepare | Builds role-specific questions, STAR stories from facts, sourced company research, questions to ask. |
| Repair sources | Checks health, diagnoses auth/robots/parse failures, proposes a config change; never bypasses compliance. |
| Learn | Records outcomes and feedback as memory/evidence; proposes preference changes for approval. |

## 6. Surfaces

- **Web GUI:** Today, Agent (runs/chat/trace), Jobs, Applications, Profile, Documents, Interviews, Sources, Settings.
- **CLI:** `scout ask`, `scout agent run`, `scout agent runs`, `scout scan`, `scout tailor`, `scout status`, `scout export`.
- **Worker:** scheduled agent goals with lease, catch-up, and run ledger.
- **API:** runs, streaming, interrupts, resources, approvals.

## 7. Trust model

- The agent cannot call an outbound tool without an approval interrupt or an already-approved request.
- Every tool call is persisted with arguments, result, status, timing, run ID, and citations.
- Every generated document claim links to facts; rejected claims block approval.
- Every application records the exact document version, file hash, approval, channel, and timestamp.
- The audit log records agent runs, approvals, state changes, and data changes.
- Delete/export are complete and user-initiated.

## 8. What Scout refuses

- Inventing experience, metrics, employers, titles, dates, eligibility, or language ability.
- Sending or submitting anything without a human approval.
- Crawling LinkedIn/Indeed or restricted boards.
- Auto-filling third-party application forms.
- Running shell commands, arbitrary code, or file operations as part of the career agent.
- Scraping recruiter profiles or building a shadow CRM.
- Hiding uncertainty or presenting an internal score as an employer's ATS score.

## 9. Success criteria

- A user can complete the full loop in one session: profile → ask → explained jobs → tailored document → approval → application → follow-up → interview prep.
- The agent's trace explains what it did and why, with citations; a user can audit any claim in two clicks.
- No unapproved outbound action; no ungrounded claim in an approved document.
- The worker catches up after 72 hours offline without losing due follow-ups.
- DeepSeek tool-calling works reliably for the defined tool set; if it does not, the model is swapped, not the architecture.
- The product remains usable when the model is unavailable (tools/API/UI), but it does not pretend an agent run happened.

## 10. Non-goals

Not a job board, not a mass auto-applier, not a resume template gallery, not a recruiter CRM, not a general agent framework, not a coding agent, not multi-tenant SaaS, not a LinkedIn scraper farm.
