# 15 — Roadmap and risks

**Status:** planning baseline
**Delivery model:** one developer, incremental commits, tests and docs with each slice
**Definition of done:** the first full version in section 4, not a demo

**Scope honesty:** the user explicitly requested the full feature set, so the plan does not cut mandated surfaces. It does reduce ceremony and implementation depth where a simpler path preserves the invariant. If time forces a cut, P2 polish is deferred (see §6), never the evidence/approval/tests spine.

## 1. Delivery principles

- Build the trust spine first: schema, evidence, approvals, state machines.
- Every slice is runnable and tested; no "big bang" integration at the end.
- Keep the deterministic path complete; add the optional model only after the workflow works without it.
- Ship docs with the feature, not after.
- Prefer one real adapter end-to-end over five half-adapters.
- Demo data is a product feature, not a test hack.

## 2. Milestones

### M0 — Plan and critique (complete before code)

- 16 planning artifacts, competitor study, source research.
- Four adversarial critiques: product, architecture, security/privacy/legal, UX.
- Decisions recorded; plan revised.
- **Exit:** plan is coherent, scope is explicit, risks are owned.

### M1 — Foundation

- Repo scaffold, `.gitignore`, `README`, MIT `LICENSE`, CI, `CONTRIBUTING`, `SECURITY`.
- `pyproject.toml`, package layout, `Settings`, logging, ULIDs/clock, error hierarchy.
- `SqlDatabase` (SQLite), migration runner, `0001_initial.sql`, repositories, ULID/ID factory.
- Test harness: temp home, no-network fixture, DB migration tests.
- CLI skeleton (`init`, `doctor`, `status`, `--version`), API skeleton (`health`, `ready`, static placeholder).
- **Exit:** `pip install -e .`, `scout init`, `scout doctor`, `pytest` pass on Windows.

### M2 — Profile and evidence

- CV upload (PDF/DOCX/TXT/MD), text extraction, deterministic proposal parser.
- Fact CRUD/merge/archive, source quote validation, CV bases.
- Preferences/constraints, completeness.
- Profile UI (identity, preferences, constraints, experience/skills/education/projects, import review).
- Tests: import, quote validation, facts, profile API, UI basics.
- **Exit:** demo profile and a real CV can produce an editable fact graph; every fact can show its source quote.

### M3 — Sources, normalization, dedupe

- Registry + packs (`global`, `il`), assisted link builder, source CRUD/health.
- Adapters: Greenhouse, Lever, Ashby, RSS, manual URL, assisted; Workable/Comeet/Adzuna/Jooble/Careerjet with fixtures and credential paths.
- Normalization (IL/global), requirement extraction, fingerprint/dedupe, stale handling.
- Source runs, health, scan orchestration, CLI `scan`, API routes.
- Sources UI + add-source wizard + run history.
- Tests: adapter contract, normalization, dedupe, robots/SSRF, pack loading.
- **Exit:** `scout scan` against fixtures creates deduped jobs; at least 3 adapters pass contract tests; IL assisted sources work.

### M4 — Matching

- Deterministic scorer, components, must-have gate, constraints, evidence, summary.
- Match persistence/versioning, feedback, re-match.
- Jobs list/detail UI with score explanation and evidence rail.
- Today v1 (new matches, strong matches, source health).
- Tests: scoring, constraints, evidence, determinism, golden matches, API/UI.
- **Exit:** every job has an explainable score with posting quotes and fact quotes; blocked/gap behaviour is correct.

### M5 — Tailoring and approvals

- Deterministic CV/cover letter composer, fact selection, claim ledger, validator, diff, versions.
- Approval request/decide/execute, human actor enforcement, payload hash, expiry, export files.
- Tailoring UI (draft, diff, claims, warnings, approval), Documents screen.
- CLI `tailor`, `approvals`.
- Tests: composer goldens, validator attacks, approval security, export hashes.
- **Exit:** a user can go from job to approved export with every claim grounded; no path bypasses approval.

### M6 — Applications, follow-ups, interviews

- Application state machine/events/documents/contacts/follow-ups.
- Worker runtime: lease, scheduler, catch-up, scan/brief/follow-ups/email stub.
- Today v2 (approvals, follow-ups, interviews, catch-up banner), Applications board/table/detail.
- Interview questions, STAR stories, research notes, mock, ICS.
- Tests: state machine, application flow, worker catch-up, interview prep.
- **Exit:** a full application can be tracked from shortlist to interview; worker catches up after downtime; follow-ups are auditable.

### M7 — Polish, docs, release

- Onboarding/demo, Settings (worker/model/email/privacy), export/backup/delete, audit viewer.
- PWA, responsive/accessibility pass, empty/error states.
- README (install, run, sources, privacy), docs/sources, docs/evidence, docs/operations.
- CI matrix, wheel smoke, E2E smoke, coverage ≥80%.
- Public GitHub repo, initial plan commit/tag.
- **Exit:** definition of done in section 4; public repo live.

## 3. Sequence and dependencies

```text
M0 ─> M1 ─> M2 ─> M3 ─> M4 ─> M5 ─> M6 ─> M7
                 │           │
                 └── M3 feeds M4; M4 feeds M5; M5 feeds M6
```

Parallelisable once M1 lands: frontend primitives/shell, source adapters, matching domain. Keep the schema/evidence/approval contracts stable; changes require a migration and test updates.

## 4. Definition of done (first full version)

- Local web GUI works (Today, Jobs, Applications, Profile, Documents, Interviews, Sources, Settings).
- CLI works: `scan`, `tailor`, `status`, `export` + `init`, `serve`, `worker`, `import`, `approvals`, `doctor`.
- Worker runs, holds a lease, catches up after downtime, and records runs.
- SQLite persistence and checksummed migrations work; Postgres path documented/tested optionally.
- Source registry + Israel pack work; assisted sources behave as designed.
- At least 3 source adapters work against fixtures; live API path is the same code.
- Job import, dedupe, and match explanation work.
- CV tailoring produces a diff with evidence links; no ungrounded claim can be approved.
- Approval is required before any outbound action; payload hash and human actor enforced.
- Application tracker works with states, events, documents, contacts, deadlines, follow-ups.
- Interview prep works from role + facts.
- Tests cover core logic, adapters, approvals, evidence, API, CLI, worker.
- README explains install, run, sources, and privacy.
- Public GitHub repo is live under `michaelatamuk`.

## 5. Risks

Likelihood/impact: H/M/L. Each risk has a mitigation and a trigger for changing course.

| # | Risk | L | I | Mitigation | Trigger / fallback |
|---|---|---|---|---|---|
| R1 | Scope explosion: 16 artifacts + full product + 3 surfaces in one build | H | H | Trust spine first; deterministic core; P1/P2 cut lines; build vertical slices | If behind, keep P0 workflow and defer P2 (weekly review, target-company lists, mock model feedback) with docs. |
| R2 | Source access/legal: boards block or terms prohibit automation | H | H | Assisted adapters, official APIs, robots, no scraping, no LinkedIn/Indeed automation | If a source is blocked, mark assisted and link out; never bypass. |
| R3 | Adapter breakage / HTML/JSON changes | H | M | Contract tests, fixtures, health, isolation, versioned raw payloads | Degrade one source, keep others; document fix path. |
| R4 | Hallucinated or ungrounded document claims | M | H | Deterministic composer, claim validator, LLM optional and rejected on failure | If validation is too strict/false positives, improve rules and add `needs_review`, never weaken approval. |
| R5 | Matching quality: explainable but shallow | M | H | Two-sided evidence, must-have gate, feedback, goldens, real fixtures; no opaque score | If precision is poor, tune lexicon/weights and surface uncertainty; do not add embeddings as a black box. |
| R6 | SQLite concurrency (web + worker) | M | M | One writer lock, WAL, busy timeout, single worker lease, integration tests | If contention appears, move worker to a separate process/queue or Postgres. |
| R7 | Worker catch-up correctness/DST/timezones | M | M | Injectable clock, ledger, coalescing tests, timezone-aware schedule | If wrong, prefer under-running to duplicate side effects; never auto-send. |
| R8 | Security: SSRF, XSS, secrets, remote exposure | M | H | Local bind, token, CSP, sanitization, SSRF guard, encrypted secrets, tests | If a vulnerability is found, stop the release, fix, add regression, disclose per SECURITY.md. |
| R9 | Privacy: personal data in logs/export/model | M | H | Redaction, no prompt storage, export warnings, local default | If leak found, rotate keys, purge logs, document. |
| R10 | LLM provider cost/latency/unavailability | M | M | Rules default, timeout, fallback, no retries, model_calls budget | If slow/expensive, disable model; deterministic path remains. |
| R11 | Frontend scope/polish vs backend time | M | M | Design tokens + primitives, focused screens, no chart library, build early | If behind, keep Today/Jobs/Tailor/Approval excellent; defer secondary polish (RTL, animations) with docs. |
| R12 | Windows-specific issues (paths, encoding, execution policy) | M | M | UTF-8 reconfigure, pathlib, PowerShell scripts, CI Windows | If blocked, document `py -m` commands and provide a `.cmd` launcher. |
| R13 | Postgres optional path untested in CI | M | L | Same portable schema, optional marker, docs | If unsupported, state SQLite-only clearly; do not claim tested Postgres. |
| R14 | Open-source licensing/dependency issues | L | M | MIT project, permissive deps, license audit, no AGPL code copied | Replace a dependency if license conflicts. |
| R15 | Name/repo collision | L | L | Checked `scout`, `scout-career`, `career-scout`; use `scout` | Rename repo/package if a conflict appears; keep brand. |
| R16 | User trust: "another AI wrapper" | M | H | Evidence, approvals, local-first, no telemetry, deterministic core, honest limits | If positioning fails, lead with the workflow and audit, not AI. |
| R17 | Data loss / corruption | L | H | Backups, atomic writes, migrations, checksums, export | Restore from backup; add integrity check to doctor. |
| R18 | Time: one session to build a large product | H | H | Prioritise runnable vertical slice, tests, docs; avoid gold-plating | Ship the definition of done at P0 quality; defer P2 explicitly. |
| R19 | Empty first Today / cold start | H | H | Demo-first onboarding; global paste-link; assisted sources labelled; demo jobs removable | If a real user sees no jobs, Today must offer paste/import, not an empty grid. |
| R20 | CV import friction / poor PDF extraction | H | M | Paste-text fallback, guided manual entry, confidence bands, original-text side-by-side | If extraction is poor, default to paste/manual; do not promise 10 minutes. |
| R21 | Robotic deterministic prose | M | M | Phrase bank, varied bullets, optional model polish, user edits | If users hate the tone, improve templates before adding more automation. |
| R22 | Retention/motivation (job search is rejection-heavy) | M | H | Calm progress framing, done state, follow-up focus, interview prep, no streak gamification | If week-3 retention is low, add opt-in reminders/digest, not spam. |
| R23 | Adapter maintenance burden | H | M | Narrow real adapter set, contract tests, assisted fallback, health | Remove a broken adapter to assisted rather than shipping a half-crawler. |
| R24 | Local data loss/backup confusion | M | H | Key-free backups, manifest hashes, doctor, restore docs, export | If restore fails, fix before claiming backup support. |

## 6. Kill criteria / course corrections

- If a source cannot be accessed within its terms, remove automated access and make it assisted. Do not soften the compliance model.
- If claim validation cannot be made reliable enough, disable model rewriting entirely and ship the deterministic composer. The product still works.
- If the worker cannot guarantee at-most-once side effects for an action, do not automate that action; keep it approval-only/manual.
- If SQLite cannot handle the measured load, keep SQLite for single-user and document Postgres; do not add a queue service.
- If the UI cannot be finished to a usable standard, ship the working screens and hide incomplete ones behind a clear "not yet" state; do not ship dead buttons.
- If time forces a cut, cut P2 features (weekly review, target-company lists, mock model feedback, PDF generation) before cutting evidence/approval/tests.

## 7. Post-first-version roadmap (not in scope now)

- Encrypted vault option (SQLCipher or app-level encryption) and OS keychain.
- Calendar integration (Google/Microsoft) with approval.
- Richer email reply matching and thread view.
- Weekly review and outcome analytics.
- Target-company/VC portfolio source packs.
- Salary negotiation module with market sources.
- Optional local embeddings for dedupe/research (not scoring).
- Signed share bundles for a coach/mentor.
- Import from LinkedIn export (user-provided file) with better parsing.
- Localization/RTL polish and more country packs (UK, DE, US, CA).
- A documented ATS application API integration if one exists with user consent.
