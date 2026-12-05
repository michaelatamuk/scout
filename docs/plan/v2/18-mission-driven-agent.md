# 18 — Mission-driven Scout: making ~75% of the product agent-owned

**Status:** v3 product redesign proposal
**Problem:** v2 kept a screen-driven workflow and made the agent own ~25% of it. That is not an agentic product; it is a workflow app with an assistant.
**Goal:** at least 75% of Scout's core user journeys are owned by the agent, with deterministic tools as capabilities and human approval as the control surface.

## 1. The design shift

Stop making the product a set of screens with actions. Make it a **set of missions with an agent that owns the plan**.

```text
Old (v2):  screen → button → tool → result
New (v3):  mission → agent plan → tool calls → observations → decisions → artifacts → next step
```

A **mission** is a durable goal the agent is responsible for:

- “Land a senior backend role in Tel Aviv, hybrid, ≥ ₪40k.”
- “Prepare me for the Acme technical screen.”
- “Fix my source coverage for Israeli tech companies.”
- “Turn my last rejection into a better positioning.”
- “Apply to the three strongest roles this week.”

The agent owns the mission from start to finish. The user steers, approves, and can take over, but the default path is the agent doing the work.

## 2. Mission model

```text
Mission
  id, type, title, goal
  status: proposed | active | waiting | blocked | done | abandoned
  priority, target (job/company/skill/market)
  success_criteria
  plan: ordered steps, each with owner (agent/tool/human), status, due
  constraints, evidence, artifacts, approvals
  next_review_at, created_by (user/agent), agent_run_ids
```

Mission types:

| Type | Agent owns | Example |
|---|---|---|
| `positioning` | profile/CV strategy, fact gaps, target roles | “Reposition me for platform roles.” |
| `market_scan` | source portfolio, coverage, scanning policy | “Find Israeli backend roles from ATS boards.” |
| `role_evaluation` | investigate, explain, compare, decide | “Is Acme worth applying to?” |
| `application` | tailor, validate, request approval, submit, record | “Apply to Acme with the best CV.” |
| `follow_up` | decide who needs a nudge, draft, approve, record | “Follow up on last week’s applications.” |
| `interview_prep` | research, questions, STAR, mock, schedule | “Prepare me for Thursday.” |
| `outcome_learning` | analyze rejections/offers, update strategy | “Why am I not getting screens?” |
| `source_repair` | diagnose, test, propose config, monitor | “AllJobs coverage is broken.” |

## 3. Agentic coverage target (~75%)

Count **core user journeys**, not buttons. The agent owns 8 of 10:

| # | Journey | Owner | Why agent |
|---|---|---|---|
| 1 | Onboarding / career positioning | Agent | Interviews the user, parses CV, proposes facts, finds gaps, builds target strategy. |
| 2 | Source portfolio & monitoring | Agent | Chooses sources, tests them, explains coverage, repairs failures, respects compliance. |
| 3 | Daily planning / brief | Agent | Prioritizes missions, approvals, follow-ups, interviews. |
| 4 | Job discovery & triage | Agent | Decides what to investigate and what to ignore. |
| 5 | Job investigation / “why this job” | Agent | Pulls requirements, evidence, constraints, explains fit/gaps. |
| 6 | Tailoring / cover letter | Agent | Composes, validates, revises, asks, requests approval. |
| 7 | Application preparation & tracking | Agent | Owns next action, documents, deadlines, state, confirmation. |
| 8 | Follow-up / reply | Agent | Decides, drafts, requests approval, records outcome. |
| 9 | Interview preparation | Agent | Researches, builds questions/STAR, quizzes, updates notes. |
| 10 | Outcome learning | Agent | Reviews results, proposes strategy changes. |

Deterministic/human-only (≤25%):

- approval decisions and outbound execution;
- data export/delete/settings;
- raw editing/advanced overrides;
- backup/restore;
- source credentials/security;
- deterministic tool execution (scoring, validation, state machines).

These are tools or control surfaces, not user journeys.

## 4. The daily loop

```text
07:30  chief_of_staff agent run
       → read career plan, missions, approvals, follow-ups, interviews, source health
       → update plan and priorities
       → execute next safe step of active missions (budgeted)
       → create approvals / questions
       → publish Today
       → schedule next review

User opens Today
       → sees Scout's plan, 3 decisions, 1 recommended action
       → approves/rejects/steers
       → agent resumes and continues

Worker
       → runs mission steps due now
       → never sends without approval
       → catches up after downtime
```

The agent is proactive: it can create a mission (“I found a role that fits; evaluate?”), start prep before the user asks, and schedule its own reviews. The user can pause/steer any mission.

## 5. User experience

### 5.1 Today

Not a dashboard. A **plan**:

```text
Scout's plan for today
1. Acme: approve the tailored CV/letter (2 min)      [Review]
2. Interview Thursday: 3 STAR stories need a result  [Answer 2 questions]
3. Follow up with Dana (due today)                   [Draft]
4. 6 new roles; 2 strong; 1 blocked by location      [Review]
5. Source coverage: Comeet company list is thin      [Fix with Scout]

Missions: 3 active · 1 waiting · 1 blocked · 2 done this week
```

### 5.2 Missions

The primary workspace. Each mission shows:

- goal and success criteria;
- agent plan (steps, status, owner);
- timeline of runs/tool calls/decisions;
- artifacts (jobs, documents, applications, interview prep);
- approvals/questions;
- “Ask Scout” thread;
- pause/steer/abandon.

### 5.3 Ask Scout

One persistent thread and a mission creator. “Find…”, “Prepare…”, “Fix…”, “Why…” create/update a mission or answer from tools. The agent can say “I need to start a mission for that; here is the plan.”

### 5.4 Screens become views

Jobs, Applications, Profile, Documents, Interviews, Sources remain, but they are **filtered views of mission state** with agent actions as the default. Manual editing is an advanced path.

- Jobs: “Scout is evaluating 4 roles”; each row has “Ask why / Start application mission”.
- Applications: “Scout's next actions”; the agent owns deadlines/follow-ups.
- Profile: “Scout's understanding of your career”; agent interviews you for gaps; forms are edit views.
- Documents: artifacts generated by missions; “Ask Scout for a variant.”
- Interviews: missions with prep plans.
- Sources: “Scout's coverage plan”; agent proposes sources/repairs.

## 6. Agent runtime mapping

- One `Scout` orchestrator `ReActAgent` + mission-specific skills.
- Mission runs: `mission_step` / `chief_of_staff` / `chat`.
- `SkillUseRail` loads the mission playbook.
- `ConfirmInterruptRail` on outbound tools.
- `AskUserRail` for missing facts/decisions.
- Worker schedules mission reviews and safe steps.
- Later: `AgentTeams` specialists (Sourcer, Analyst, Writer, Coach) with the orchestrator.

Tools stay deterministic: score, validate, compose, source scan, CRM, approvals.

## 7. Data model additions

```sql
missions(id, type, title, goal, status, priority, success_criteria,
         constraints_json, created_by, created_at, updated_at, next_review_at)
mission_steps(id, mission_id, seq, title, owner, status, due_at, input_json,
              output_json, agent_run_id, created_at, updated_at)
mission_events(id, mission_id, at, type, summary, data_json, actor, agent_run_id)
mission_artifacts(mission_id, kind, entity_type, entity_id, created_at)
career_plan(id, week_start, priorities_json, summary, created_at, updated_at)
agent_commitments(id, mission_id, kind, due_at, status, note, created_at)
agent_suggestions(id, mission_id, kind, title, rationale, status, created_at)
```

`agent_runs` gets `mission_id`. Every run belongs to a mission or chat.

## 8. Metrics: agentic coverage

- **Coverage:** % of core journeys whose default path is an agent mission. Target ≥75%.
- **Mission completion:** % of missions completed without the user manually driving a tool.
- **Agent usefulness:** % of agent-proposed steps accepted/approved.
- **Recovery:** % of tool failures the agent resolves without user intervention.
- **Time-to-approved:** per application/document.
- **Approval integrity:** 100% outbound with human approval.
- **Evidence coverage:** 100% approved claims grounded.

If coverage drops below 75% because users prefer buttons, that is a product signal: either the agent is not good enough or the journey should not be agentic. Do not fake coverage with agent calls around deterministic screens.

## 9. What changes from v2

| Area | v2 | v3 |
|---|---|---|
| Unit of product | Job/screen | Mission |
| Agent role | Assistant for selected tasks | Owner of all core journeys |
| Today | Brief + cards | Scout's plan + decisions |
| UI | 8 screens with actions | Mission workspace + filtered views |
| Profile | Form wizard | Agent interview + edit views |
| Sources | Settings CRUD | Agent coverage plan + repairs |
| Applications | Tracker | Agent-owned next actions |
| Interview prep | Button | Mission with plan |
| Worker | Scheduled jobs | Mission step scheduler |
| Data | Jobs/applications | Missions/plans/commitments |
| Success metric | Features | Mission completion + agentic coverage |

## 10. Risks

- **Agentic theatre:** wrapping deterministic buttons in agent calls does not count. The agent must make real decisions.
- **Cost/latency:** missions can sprawl. Budgets, priorities, and “safe steps” limits.
- **User control:** steering, pause, inspect plan, manual override.
- **Reliability:** tools/validators; agent can fail without corrupting state.
- **Over-automation:** never send without approval; no shell/file tools.
- **Eval:** mission-level tests, not just tool calls.

## 11. Definition of done (v3)

- 8/10 core journeys have an agent-owned default path.
- A user can create a mission in natural language, watch the plan execute, approve outbound actions, and see artifacts.
- Today is a plan, not a dashboard.
- Daily chief-of-staff run updates missions and proposes decisions.
- Profile onboarding is an agent interview.
- Source coverage is an agent plan, not a settings table.
- Applications/interviews are mission views with agent-owned next actions.
- Mission/trace/evidence/approval data is complete and exportable.
- The agent can fail safely; the user can take over any mission.
