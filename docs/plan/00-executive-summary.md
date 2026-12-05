# Scout — executive summary

**Status:** planning baseline, December 2026
**Product:** a personal career agent, local-first, single-user, open source (MIT)
**Repo:** `https://github.com/michaelatamuk/scout`
**Working name:** Scout. `scout`, `scout-career`, and `career-scout` were all unclaimed on GitHub at the start of planning; `scout` is used.

## The one-sentence product

Scout turns a job search into an evidence-backed, auditable workflow: it finds and explains jobs, tailors documents without inventing claims, asks for approval before anything leaves the machine, and carries the application through follow-up and interview preparation.

## The problem

Job seekers do not lack job listings. They lack a reliable system for deciding **which** listings deserve attention, proving **why**, producing documents that are both relevant and truthful, and remembering **what was sent, when, to whom, and what happens next**. Existing tools are fragmented:

- job boards optimise for inventory and recruiter revenue, not the candidate's decision;
- resume tools optimise for keyword scores and generated prose, often with no grounding;
- trackers record applications but do not discover, tailor, or prepare;
- auto-appliers optimise for volume and transfer legal, reputational, and quality risk to the user.

Scout's thesis: **the durable product is the workflow and its evidence, not the model call.** The LLM is an optional editor; the system must work deterministically, offline, and without a cloud account.

## The wedge

1. **Explainable fit, two-sided evidence.** Every match reason cites a line from the posting and a fact from the profile. Gaps and deal-breakers are shown with the same rigour as strengths.
2. **Grounded by construction, reviewed by a human.** Tailored documents are assembled from evidence-backed facts; every generated claim stores fact IDs and the source quote. Model output is optional and must pass the same validator. This is designed to reduce ungrounded claims, not a mathematical guarantee; the user reviews every document.
3. **Approval is a data model, not a dialog.** Outbound actions require an explicit approval record with a payload hash, preview, risk notes, decision actor, and execution result.
4. **Country packs, not a country.** A source registry with adapters, compliance classes, and country tags. Israel is the first pack; adding a country is data and adapter work, not a fork.
5. **Local-first, zero telemetry.** SQLite, local files, encrypted secrets, localhost by default. The worker catches up after sleep or shutdown.

## What ships in the first full version

All of it is one installable Python package plus a built React PWA:

- daily brief and approval inbox;
- profile, CV import, structured career facts with evidence;
- source registry, Israel pack, global ATS/API/RSS adapters, manual URL import;
- normalization, dedupe, explainable matching, feedback;
- tailored CV and cover letter with diff, claim-to-fact links, and export;
- application tracker with states, events, contacts, deadlines, follow-ups;
- interview preparation with questions, STAR stories grounded in facts, company research notes;
- worker with durable run ledger, lease, catch-up, source health;
- CLI: `scan`, `tailor`, `status`, `export`, plus `init`, `serve`, `worker`, `import`, `approvals`, `doctor`;
- local web GUI: Today, Jobs, Applications, Profile, Documents, Interviews, Sources, Settings;
- tests for domain logic, adapters, approvals, evidence, API, CLI, worker, and a frontend smoke path;
- public GitHub repository with CI, docs, and an honest limitations page.

## Deliberate non-goals

Not a job board. Not a mass auto-applier. Not a resume template gallery. Not a recruiter CRM. Not a general agent framework. Not multi-tenant SaaS. Not a LinkedIn scraper farm. No fake accounts, no CAPTCHA bypass, no automated submission inside LinkedIn or Indeed.

## How success is judged

The first version is done when a new user can, on one laptop and with no cloud account:

1. import a CV and create a profile with preferences and constraints;
2. configure at least one real source (or load the offline demo) and scan it;
3. see deduplicated jobs with a fit score that names specific posting lines and CV facts;
4. generate a tailored CV and cover letter, inspect the diff, and see every claim linked to a fact;
5. create an application, approve the outbound action, export the documents, and record what was sent;
6. schedule a follow-up, run the worker after a simulated shutdown, and see the missed work caught up;
7. prepare for an interview using questions and STAR stories derived from the same facts;
8. export the full audit trail and delete all local data.

Quality bars: no ungrounded claim can reach an approved document; no outbound action can execute without an approval row; no adapter can bypass the compliance gate; no test suite may depend on the public internet.

## Key risks and posture

| Risk | Posture |
|---|---|
| Job-board terms and anti-scraping enforcement | Prefer official APIs, RSS, email alerts, and assisted links. LinkedIn and Indeed are never crawler targets. |
| Hallucinated experience in documents | Deterministic composer is the default; claims are validated against facts; LLM is opt-in and cannot add facts. |
| PII and credential exposure | Local-only by default, encrypted secrets, no telemetry, redacted logs, explicit export/delete. |
| Source breakage | Adapter contract tests, fixtures, health state, per-source isolation, graceful degradation. |
| Workflow complexity | Today and the approval inbox are the spine; every other screen is reachable from a job or application. |
| LLM cost/vendor lock-in | Rules engine works with zero model calls; any OpenAI-compatible endpoint is optional. |

## Planning artifacts

The full set is indexed in [`README.md`](README.md): product brief, users/JTBD, competitor study, feature spec, UX flows, domain model, architecture, API, sources/country packs, matching/tailoring, evidence/approvals, security/privacy/legal, test strategy, deployment, roadmap/risks, open questions. The plan was reviewed by four adversarial sub-agents; their critiques and the resulting decisions are recorded in [`../critique/`](../critique/).
