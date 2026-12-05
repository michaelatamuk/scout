# 01 — Product brief

**Status:** planning baseline
**Owner:** Michael Atamuk
**Last reviewed:** 2026-12-05

## 1. The job to be done

> "Help me run a serious job search without spending my evenings copying the same CV, second-guessing whether a role fits, losing track of what I sent, or catching myself exaggerating."

The job has four connected jobs underneath it:

1. **Triage** — "Show me the few roles worth my time today, and tell me why."
2. **Translate** — "Turn my real experience into a CV and letter for this specific role without inventing anything."
3. **Control** — "Let me see and approve exactly what leaves my machine, and keep a record of it."
4. **Follow through** — "Tell me what to do next, remind me, and prepare me for the conversation."

## 2. Why now

Three shifts make this product feasible as a local tool:

- **Public ATS APIs and structured data.** Greenhouse, Lever, Ashby, and Workable expose public job-board endpoints; many company careers pages publish `JobPosting` JSON-LD. A useful source layer no longer requires scraping job boards.
- **Local models and cheap APIs.** A deterministic rules engine can do the matching and assembly; an optional local or hosted model can improve prose without becoming a dependency.
- **Trust has become the differentiator.** The market is full of keyword scores, generated bullets, and auto-apply volume. Candidates and employers both feel the quality problem. Evidence and approval are now product features, not compliance paperwork.

## 3. Product principles

1. **Evidence over assertion.** A claim without a source is a bug. A score without a reason is a bug. This raises the floor; it does not replace human review, and the UI never claims a perfect truth guarantee.
2. **The user is the actor.** Scout prepares; the person decides. No outbound action without an approval record.
3. **Local-first, cloud-optional.** The default install works offline for everything except fetching sources and optional model calls. Data never leaves the machine unless the user configures an integration.
4. **Deterministic core, optional intelligence.** Matching, assembly, diffing, state machines, and exports work with no model. Models are editors behind a validator.
5. **Compliance is architecture.** Source adapters declare their access mode. The registry refuses unsupported modes; robots and rate limits are enforced centrally.
6. **Boring, inspectable storage.** SQLite and files. A user can open the database, export everything, and delete everything.
7. **One workflow, three surfaces.** Web for judgement, CLI for automation, worker for time. They share the same application layer and data model.
8. **Country is data.** A country pack binds sources, cities, languages, currencies, and compliance notes. The workflow is not Israeli or American.

## 4. The workflow

```text
                 ┌──────────────────────────────────────────────────────────┐
                 │                        PROFILE                           │
                 │ identity · preferences · constraints · evidence-backed    │
                 │ experience · skills · achievements · CV bases             │
                 └───────────────┬──────────────────────────────────────────┘
                                 │
  sources ── fetch ── normalize ── dedupe ── match ── explain ── daily inbox
                                 │                              │
                                 │                    user shortlists
                                 │                              │
                                 │                    tailor CV + letter
                                 │                              │
                                 │                    diff + claim evidence
                                 │                              │
                                 │                    APPROVAL (explicit)
                                 │                              │
                                 │                 export / open / submit
                                 │                              │
                                 └──────────────► application record
                                                        │
                                   events · documents · contacts · deadlines
                                                        │
                                        follow-ups · replies · interviews
                                                        │
                                             outcomes → feedback → learning
```

## 5. Surfaces

### 5.1 Local web GUI (primary)

A React PWA served by the local FastAPI process. Screens: **Today**, **Jobs**, **Applications**, **Profile**, **Documents**, **Interviews**, **Sources**, **Settings**. Onboarding is a first-run flow, not a marketing page. The design language is an editorial field notebook: warm paper, ink, moss, clay; dense but calm; strong typographic hierarchy; no dashboard confetti.

### 5.2 Background worker

A lease-protected loop that runs scans, source health checks, email reply checks (optional), follow-up scheduling, daily briefs, and housekeeping. It writes a durable `job_runs` ledger and catches up after downtime. It can run only while the laptop is awake, or on a small home server. `scout worker --once` exists for cron, tests, and constrained environments.

### 5.3 CLI

Automation and testing surface:

```text
scout init [--demo]
scout serve
scout worker [--once]
scout scan [--source SLUG] [--all]
scout import <url>
scout tailor <job-url-or-id>
scout status [--json]
scout export [--dir DIR]
scout approvals list|approve|reject
scout doctor
```

All commands support `--json` where useful and stable exit codes. The CLI never bypasses approval: `tailor` creates drafts; only `approvals approve` + an execution command can move an outbound artifact.

## 6. What Scout owns

| Area | What Scout owns | What it deliberately does not own |
|---|---|---|
| Discovery | Configurable sources, normalization, dedupe, freshness, health | A public job inventory, recruiter postings, sponsored ranking |
| Matching | Explainable score, gaps, risks, hard constraints | A promise of ATS passage or hiring probability |
| Documents | Fact-grounded CV/letter variants, diffs, versions, exports | A template marketplace or generic resume writing |
| Applications | State, events, sent-document versions, contacts, deadlines, follow-ups | Recruiter CRM, multi-user pipelines |
| Interviews | Role-specific questions, STAR stories from facts, research notes, mock prompts | Live covert interview assistance or impersonation |
| Trust | Evidence links, approvals, audit log, provider metadata, export | Certification, legal advice, background-check services |

## 7. Data and trust model in one page

- **Fact**: an atomic, user-owned statement (achievement, skill, role, education, language, project). Facts can carry metric, scope, source document, source quote, and verification state.
- **Job line**: a normalized requirement, responsibility, or signal extracted from a posting, stored with its exact quote and section.
- **Match evidence**: a link between a job line and a fact (support), or a job line with no fact (gap/risk). Scores are sums of weighted evidence, never an opaque model output.
- **Document claim**: a sentence or bullet in a tailored document. It stores the fact IDs that justify it. The validator rejects a claim with no facts or with a quote that does not occur in the fact corpus.
- **Approval**: a request to perform an outbound action, with kind, payload, preview, payload hash, risk notes, and status. Execution re-checks the hash. The audit log records who decided and what happened.
- **Application event**: every state change and outbound artifact, append-only, with actor and timestamp.

## 8. Business and licensing model

Scout is MIT-licensed local software. There is no hosted tier in the first version, no telemetry, no account system, and no monetisation of user data. This is a deliberate product decision: the trust proposition only works if the user can inspect the code, own the database, and run it without a vendor. A future hosted sync or team edition would be a separate product with a separate data model; it is not in scope.

## 9. Measures of product quality

**Eval invariants** (tested, not field metrics): every approved document claim has a valid fact link; no outbound action lacks an approval; worker catch-up loses no due follow-up. These are design gates, not customer outcomes.

**Product outcomes** (measured voluntarily, never by telemetry):

- **Time to first explained shortlist** — under 10 minutes with demo data; under 30–45 minutes with a real CV because import review takes real time.
- **Triage precision** — share of top-10 daily matches the user marks "worth applying" (target >50% after two weeks of feedback).
- **Time to approved document** — median under 5 minutes once a base CV exists.
- **Follow-through** — share of active applications with a next action and due date (target 100% by design; verify with export).
- **Recovery** — user-confirmed: after a 72-hour shutdown, no due follow-up is lost, scans are coalesced, the brief is current.
- **Retention** — week-3 return rate among opt-in pilot users; no in-app analytics. Gathered through local export and interviews.

The no-telemetry design means product metrics are gathered through opt-in pilots, not instrumentation. We do not pretend otherwise.

## 10. Constraints that shape the build

- One developer, one repository, no external services required for tests.
- Python 3.12+ backend, React 19 + TypeScript frontend, SQLite default, Postgres optional.
- The plan must be complete before code; the build must be incremental, tested, and documented.
- No personal data, CVs, secrets, or tokens in the repository or CI.
- Respect robots.txt, terms of service, rate limits, and platform-specific access modes.
- No auto-apply without explicit approval; LinkedIn and Indeed remain user-assisted.

## 11. Elevator pitch

> Scout is a private career agent that runs the whole job search as a workflow: it finds roles from sources you configure, explains every match with evidence from the posting and your real experience, tailors documents without inventing claims, asks before anything leaves your machine, and then tracks the application through follow-up and interview prep. It runs on your laptop, stores everything locally, and shows its work.
