# 05 — UX and screen map (agentic)

**Status:** v2 plan
**Design language:** field notebook + agent console. Calm editorial surfaces for documents, a precise trace for agent work.

## 1. Experience principles

1. **The agent is visible, not anthropomorphic.** Show goals, tool calls, results, citations, and approvals. Do not show private chain-of-thought or pretend feelings.
2. **Ask, then inspect.** The primary interaction is a goal box; the trace is one click away. The UI must never hide what the agent did.
3. **Today is a briefing, not a dashboard.** 3–5 decisions, one recommended action, a done state.
4. **Approval is a pause, not a dialog.** An outbound tool call stops the run; the user sees the exact payload and resumes.
5. **Evidence is a margin note.** Highlights open the quote/fact; the default view is not a wall of citations.
6. **Manual control remains.** Every agent action has a UI equivalent; the user can work without the model.
7. **Hebrew content is first-class.** `dir="auto"`, Hebrew-capable fonts, RTL-correct posting/diff/export.
8. **No dead ends.** Model down, source broken, budget exceeded: explain and offer the next step.

## 2. Screen map

```text
/ (Today)
├─ /agent                    Agent console: goal box, active run, recent runs
│  └─ /agent/runs/:id        Run trace: messages, tools, results, interrupts, artifacts
├─ /jobs                     Jobs list + filters
│  └─ /jobs/:id              Job detail + Ask Scout + match evidence
├─ /applications             Table + board
│  └─ /applications/:id      Timeline, documents, contacts, follow-ups, interviews
├─ /profile                  Identity, preferences, constraints, facts, CV bases
├─ /documents                Generated + uploaded documents
│  └─ /documents/:id         Preview, claims, diff, versions, exports, approval
├─ /interviews               Upcoming/past
│  └─ /interviews/:id        Questions, STAR, research, mock, notes
├─ /sources                  Registry, health, runs, assisted links
├─ /settings                 Worker, model, email, privacy, export/delete
└─ /onboarding               Demo-first setup
```

## 3. Global shell

- Left rail: **Today, Missions**, Agent, Jobs, Applications, Profile, Documents, Interviews, Sources; bottom Settings + worker/model status.
- Top bar: context title, global "Ask Scout" input, run status (idle/thinking/tool/blocked), theme.
- Agent status pill: `idle`, `thinking`, `calling source.scan`, `waiting for you`, `offline`.
- Mobile: bottom tabs (Today, Missions, Agent, Jobs, More); approval and trace screens full-page.

### 3.1 Missions is the primary workspace

```text
Missions
+ New mission: "Land a senior backend role in Tel Aviv, hybrid, >= 40k"

Active
  ● Land a senior backend role       3 steps today · next review 18:00
     [Open] [Pause] [Steer]
  ● Prepare for Acme technical screen 2 questions need you · Thu 10:00
  ● Follow up on last week's apps     1 draft waiting

Waiting
  ⏸ Acme application                  approval: export CV v3

Done this week
  ✓ Source coverage repair            added 2 Comeet boards
```

Mission page:

```text
Land a senior backend role
Goal · success criteria · constraints
Plan
  1 ✓ Scan configured sources (agent)
  2 ✓ Evaluate 6 new roles (agent)
  3 ⏸ Approve CV for Acme (human)
  4 ○ Open ATS and submit (human)
  5 ○ Follow up in 7 days (agent)
Timeline: runs, tools, decisions, artifacts
[Ask Scout] [Pause] [Steer] [Abandon]
```

- The agent can create a mission proactively; it appears as a suggestion with rationale.
- A mission can be paused/steered; the user can take over any step.
- Screens link back to the mission that produced them.

## 4. Today

```text
Saturday 5 December                         [Ask Scout: "find backend roles..."]
Good morning, Michael. The agent ran at 07:30.
6 new matches · 2 strong · 1 approval waiting · 1 follow-up due

┌ Daily brief (agent) ──────────────────────────────┐  ┌ Needs you ──────────┐
│ "Three roles are worth your time today. The      │  │ Approve export      │
│  strongest is Acme (ready 49, potential 93)...   │  │ Acme CV v3          │
│  [Why] [Open trace]                              │  │ [Review]            │
└───────────────────────────────────────────────────┘  └─────────────────────┘
┌ Strong matches ───────────────────────────────────┐  ┌ Next actions ───────┐
│ Acme · Senior Backend · 49 ready / 93 potential   │  │ Follow up with Dana │
│ Tel Aviv · hybrid · ₪45–60k · Greenhouse           │  │ Interview Thu 10:00 │
│ Why: Python, PostgreSQL, distributed systems       │  │ 2 deferred today    │
│ Gap: Kubernetes ownership                          │  └─────────────────────┘
│ [Open] [Ask why] [Tailor]                          │
└───────────────────────────────────────────────────┘
Source health: 3 okay · 2 assisted · 1 needs key     (footer, not hero)
```

The brief is an agent artifact with citations. "Open trace" shows the run that produced it.

## 5. Agent console

```text
Agent
┌ Goal ─────────────────────────────────────────────────────────────────────┐
│ Find backend roles in Tel Aviv, hybrid, at least ₪40k, explain the top 3.  │
│ [Run]  [Use my profile]  [Budget: standard]                               │
└───────────────────────────────────────────────────────────────────────────┘
Active run
  ● thinking  1.4s   model deepseek-chat   tools 3/12   cost 0.002
  ✓ context.profile
  ✓ jobs.search {city: "Tel Aviv", remote: "hybrid", min_salary: 40000}
  ✓ match.explain {job_id: "job_..."}
  ⏸ approvals.request {kind: "export_document"}   [Review approval]
  … streaming answer
Recent runs
  Today 07:30  daily_brief    ok   6 matches, 1 approval    2.1k tokens
  Yesterday    scan_triage    ok   12 new, 3 duplicates     1.8k
```

Run detail shows:
- user goal, run kind, model, prompt version, budget;
- message stream (final/user-visible only);
- tool calls with arguments, bounded results, citations, timing;
- interrupts and decisions;
- artifacts (brief, document, application event);
- final summary;
- "what the agent did not do" (skipped sources, gaps, unverified claims);
- cancel/resume/re-run.

## 6. Approval as HITL interrupt

```text
⏸ Agent paused: export documents for Acme
Action: export CV + cover letter (v3, v2)
Files: cv-acme-v3.md/html, cover-acme-v3.md/html
Application: Acme — Senior Backend (shortlisted)
Risks: ATS asks for salary expectation; no visa sponsorship stated
Payload hash: 8f3c… (details)
[Approve & export] [Edit draft] [Reject with feedback]
```

- The run is genuinely paused by `ConfirmInterruptRail`; no tool side effect has happened.
- Approve resumes the agent with `InteractiveInput`; the tool then executes and the trace records the result.
- Reject returns feedback to the agent; it can revise and ask again.
- Background runs can create a pending approval without an active HTTP connection; the UI later resolves it and resumes the run.
- The hash is in details, not the headline.

## 7. Job detail / Ask why

- Header: title, company, location, remote, salary, source, ready/potential.
- Tabs: Match, Posting, Tailor, Activity.
- Match: summary, component bars, top 3 support + 2 gaps, risks, "Ask Scout why" (streams a grounded answer with citations).
- Evidence chips open the exact posting line and fact quote.
- Actions: Shortlist, Not today, Hide, Tailor, Open source.
- Agent trace link: "The agent looked at this role in run 01J…".

## 8. Tailoring

- Goal: "Tailor for Acme, concise, one page" or button.
- Agent calls composer/validator; UI shows Draft, Diff, Claims, Trace.
- Claim rail: validation state, facts, quotes, "Add fact", "Confirm wording".
- If the agent rewrites, the validator may reject; UI shows why and offers revert.
- Export: one review + one "Approve & export", which creates approval, resumes interrupt, writes files, links application.
- No hidden edits; base CV unchanged.

## 9. Applications

- Table first: role, company, state, next action, deadline, aging, documents, last event.
- Detail: timeline (including agent runs), documents sent with hashes, contacts, follow-ups, interviews, notes.
- State select only legal transitions; `applied` requires exported docs + executed approval + human assertion.
- Agent can propose next action; user can accept/edit.
- Board view P1.

## 10. Interviews

- List: upcoming/past, stage, company, status.
- Detail: Prepare (agent), Questions, STAR, Research, Mock, Notes.
- Questions grouped by must-have/gap/behavioral/company/ask-them; reasons shown.
- STAR stories link facts; missing result visible.
- Research notes have sources; agent summaries cite them.
- Mock: text answer + checklist/grounded feedback; no hireability score.

## 11. Sources

- Cards by pack; mode badge (API/RSS/Assisted/Manual); health; last run.
- "Run now" for fetchable; "Open search"/"Paste job" for assisted.
- Agent source-repair run: diagnosis + proposed config; user approves changes.
- Add source: adapter, config, compliance preview, test; no generic scraper.

## 12. Settings

- Model: provider (DeepSeek default), base URL, model, key (write-only); test; token budget; privacy notice.
- Agent: max iterations, timeout, daily budget, approval TTL, trace retention.
- Worker: schedule, pause, run now, last/next.
- Email: optional IMAP/SMTP; read-only default; approval to send.
- Privacy: export, delete, logs, model data notice.
- About: versions (Scout, openjiuwen, prompt), schema, runtime status.

## 13. States and errors

| State | UX |
|---|---|
| Model offline/unconfigured | "Agent is offline. Configure DeepSeek in Settings or use manual tools." No fake brief. |
| Tool error | Inline error with category, retry/propose fix; run continues if safe. |
| Budget exceeded | Run stops; trace + partial result; "raise budget / narrow goal". |
| Interrupt | Approval card; run paused; no side effect. |
| Validation failure | Claim highlighted; agent can revise; approval blocked. |
| Source blocked | Explain robots/terms; assisted link; never bypass. |
| DB migration | Block writes; backup/upgrade instructions. |
| Offline shell | PWA shell only; API unavailable; start command. |

## 14. Accessibility and content

- Semantic landmarks; keyboard nav; visible focus; labels; `aria-live` for streaming/status.
- Score has text verdict, not color alone; evidence has text labels.
- Contrast-safe tokens; warnings use ink + icon + clay rule.
- `prefers-reduced-motion`; no auto-playing animation; streaming can be paused.
- Hebrew content `dir="auto"`, font stack with Hebrew coverage; RTL-correct posting/diff/export.
- Plain-language validation ("This sentence names Stripe, which isn't in your CV"), not internal IDs.
- No emoji-only icons; tool names are humanised.

## 15. UX acceptance

1. A new user can run a demo agent goal and see a trace in under 2 minutes.
2. A user can ask "why this job" and get a grounded answer with two citations.
3. A user can tailor, validate, approve, and export in under 5 minutes.
4. An approval interrupt is understandable without reading docs; rejecting with feedback resumes the agent.
5. A user can find the exact document version sent in two clicks.
6. A user can see what the agent did not do (skipped sources, gaps).
7. Keyboard-only and screen-reader flows cover triage, approval, and follow-up completion.
