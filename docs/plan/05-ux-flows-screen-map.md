# 05 — UX flows and screen map

**Status:** planning baseline
**Design language:** "field notebook" — warm paper, ink, moss, clay; editorial typography; dense information with calm spacing; evidence is always one click away.

## 1. Experience principles

1. **Today is the product.** A user should be able to run the search from one screen for days at a time. Everything else is depth. **Capture is the first action**: a global "Paste job link" sits on Today because the user's real behaviour often starts with a link from WhatsApp, LinkedIn, or a friend.
2. **Demo-first, then real.** A new user sees a complete example brief in two minutes, then replaces it with their own CV and sources. Assisted sources are labelled "opens a search", not "fetches jobs"; the first Today must never be empty by accident.
3. **Approval feels physical.** The approval card shows exactly what will leave, where, in which version, with a hash available in details. Approve is deliberate, not a toggle. For exports, one review and one "Approve & export" action is enough; email and submission keep a second gate.
4. **Diffs, not surprises.** Tailoring always shows what changed against the base. A generated sentence with no evidence is visually flagged.
5. **Nothing dead-ends.** Empty states offer the next action; errors say what to do; every source failure has a fix path.
6. **Fast, keyboard-first.** `g t` Today, `g j` Jobs, `g a` Applications, `g p` Profile, `/` search, `j/k` list navigation, `Enter` open, `Esc` close. Shortcuts are optional, documented in a help sheet.
7. **Mobile is triage, desktop is work.** On small screens the user can read Today, approve, and review matches; heavy editing is desktop-first but not broken on mobile.
8. **Evidence is a second layer.** The first view shows 3 things that matter; quotes and claim ledgers open on demand.

## 2. Screen map

```text
/ (Today)
├─ /jobs                         Jobs list + filters
│  └─ /jobs/:id                  Job detail
│     ├─ tab: Match              score, why, gaps, risks, requirements
│     ├─ tab: Posting            normalized + original source
│     ├─ tab: Tailor             generate → diff → claims → approve
│     └─ tab: Activity           job state, application link, notes
├─ /applications                 Board + table
│  └─ /applications/:id          Application detail
│     ├─ overview                state, next action, deadlines
│     ├─ documents               sent versions + exports
│     ├─ timeline                events, emails, notes
│     ├─ contacts                people + conversations
│     └─ interviews              linked interviews
├─ /profile
│  ├─ identity                   contact + links + summary
│  ├─ preferences                roles, locations, remote, salary, languages
│  ├─ constraints                authorization, visa, relocation, notice
│  ├─ experience                 roles, achievements, evidence
│  ├─ skills                     grouped, proficiency, evidence
│  ├─ education                  degrees/certifications
│  ├─ projects                   portfolio/projects
│  └─ cv bases                   imported/edited bases, default
├─ /documents                    uploaded + generated
│  └─ /documents/:id             preview, claims, diff, versions, exports
├─ /interviews                   upcoming + past
│  └─ /interviews/:id            questions, STAR, research, notes, mock
├─ /sources                      registry by pack/country
│  ├─ source detail              config, health, runs, compliance
│  └─ add source                 ATS / RSS / assisted / manual
├─ /settings
│  ├─ general                    theme, locale, week start
│  ├─ worker                     schedule, pause, run now
│  ├─ model                      rules/OpenAI-compatible, test
│  ├─ email                      IMAP/SMTP, test, privacy
│  ├─ privacy                    export, delete, logs
│  └─ about                      version, license, sources of truth
└─ /onboarding                   first run (also resumable from Today)
```

Routes are hash-based (`#/jobs/:id`) so the PWA works when served from a subpath and there is no server route coupling. The API is under `/api`.

## 3. Global shell

**Desktop (≥ 1080 px):**

```text
┌──────────────┬────────────────────────────────────────────────────────────┐
│ SCOUT        │  Today · Saturday 5 December        [Search]  [Worker ●]   │
│ compass mark │────────────────────────────────────────────────────────────│
│              │                                                            │
│ ● Today      │  Good morning, Michael.                                    │
│ ○ Jobs   12  │  6 new matches · 2 strong · 1 approval waiting              │
│ ○ Applications│                                                            │
│ ○ Profile    │  ┌── Daily brief ────────────────────────────────────────┐  │
│ ○ Documents  │  │ ...                                                   │  │
│ ○ Interviews │  └───────────────────────────────────────────────────────┘  │
│ ○ Sources    │                                                            │
│              │  ┌── Strong matches ───────────┐ ┌── Needs you ────────┐  │
│              │  │ job card                    │ │ approval card        │  │
│              │  └─────────────────────────────┘ └──────────────────────┘  │
│ ─────────    │                                                            │
│ Settings     │                                                            │
│ v0.1.0 local │                                                            │
└──────────────┴────────────────────────────────────────────────────────────┘
```

- Left rail: brand, primary nav with live counts, worker status dot, settings, version.
- Top bar: contextual title/crumb, search (opens command palette), worker pill, theme toggle, help.
- Main canvas max-width 1240 px; content can go full-width for Jobs split view and Applications board.
- Mobile: bottom tab bar (Today, Jobs, Applications, Profile, More), sticky top bar; detail screens full-page.

**Visual tokens:**

```css
--paper #f6f4ee; --card #fffdf8; --ink #17201b; --muted #667069;
--line #e3ded2; --moss #2f5d50; --moss-soft #e7efe9;
--clay #b9573a; --clay-soft #f8e8e2; --ochre #c99433;
--success #2f7d57; --warning #a66a12; --danger #a63d3d;
--serif: Georgia, "Iowan Old Style", "Times New Roman", serif;
--sans: "Segoe UI", system-ui, -apple-system, sans-serif;
--mono: "Cascadia Mono", Consolas, ui-monospace, monospace;
```

Dark mode swaps paper/ink and deepens moss/clay; status colors retain contrast. Headings use the serif; body uses sans at 14–15 px; evidence quotes use a left rule and mono/serif italic; numeric scores use tabular figures.

## 4. First-run onboarding

Goal: from install to a useful Today in under 2 minutes with demo, under 30–45 minutes with a real profile (CV review is real work).

```text
1. Welcome
   "Scout is a private career agent. It runs on this machine.
    Nothing is sent without your approval."
   [See a complete demo]  [Set up with my CV]

2. Demo (default)
   A fictional profile, 4 jobs, a match explanation, a tailored CV,
   an approval, an application, and an interview.
   "This is a complete example. Replace it whenever you like."
   [Explore the demo] [Start my own setup]

3. You
   name · headline · email · location · links
   [Continue]

4. Your CV
   [Drop PDF/DOCX/TXT] or [Paste CV text] or [Start from scratch]
   → parsing progress → review proposals
   "We found 3 roles, 11 achievements, 14 skills. Accept the 8 confident
    ones? Review these 3 first."
   [Accept confident] [Review each] [Paste text instead]

5. What you want
   target roles · seniority · locations · remote · salary · languages
   [Continue]

6. Constraints
   work authorization · visa needs · relocation · notice period
   [Continue]

7. Sources
   Israel pack: AllJobs, Drushim, JobMaster, JobNet, Comeet, Janglo,
   Nefesh B'Nefesh, LinkedIn, Indeed
   Each label says what it does: "opens a search" or "fetches jobs".
   [Paste a job link] [Use demo jobs] [Add a company board]
   [Finish setup]

8. Today
   "Your first brief is ready. Paste a link any time; Scout will scan
    automated sources at 07:30."
```

Rules: every step skippable; progress saved; the demo is clearly labelled and removable in one action; no account, no email verification, no marketing. The first real brief is populated by demo jobs, a pasted link, or a configured API source — never an empty screen with no explanation.

## 5. Flow: daily triage

1. Today loads the latest brief + live counts, a visible session progress ("2 of 5 cleared"), and a prominent **Paste job link** action.
2. The user sees 3–5 top matches with an effort estimate. Each card: score ring, verdict, company, title, location/remote, salary, source, age, one-line "why", one-line "gap".
3. Click opens Job detail with the Match tab active.
4. Actions: Shortlist, Not today (defer), Hide, Tailor, Open source. Inline in the card on desktop; in the detail on mobile.
5. Shortlisting moves the job's inbox state and creates an application in `shortlisted` (or prompts if one exists).
6. Hide asks for an optional reason (not a fit, location, company, salary, other) and feeds matching feedback.
7. The session counter reaches a real done state: "You're done for today. 3 shortlisted, 1 approval waiting, 2 deferred." Source health lives in a quiet footer badge, not the main loop.

**Empty state:** "No new matches today. Scout scanned 4 sources at 07:30; 12 jobs were seen, 9 were duplicates or expired, 3 were below your threshold. [Adjust preferences] [Run a scan]".

**Source failure state:** a quiet footer badge reads "2 sources need attention" and opens a detail panel. Assisted sources are never errors; they show "opens a search" with a Paste link action. The main loop does not become an ops dashboard.

## 6. Flow: job detail and fit explanation

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ ← Jobs     Senior Backend Engineer · Acme                    82 strong   │
│ Tel Aviv · Hybrid · ₪45–60k/mo · Greenhouse · posted 2d ago              │
│ [Shortlist] [Tailor CV + letter] [Open posting] [Hide]                    │
├───────────────────────────────────────────┬──────────────────────────────┤
│ Match  Posting  Tailor  Activity          │  Why 82                      │
│                                           │  Skills        28/35         │
│ Why this job                              │  Experience    18/20         │
│ Strong match on Python, PostgreSQL,       │  Role          9/10          │
│ distributed systems. One must-have gap:   │  Location      15/15         │
│ production Kubernetes ownership.          │  Salary        10/10         │
│                                           │  Language       5/5          │
│ Must-haves                                │  Authorization  5/5          │
│ ✓ 5+ years backend      [posting quote]   │                              │
│   → "5+ years..."       [fact quote]      │  Risks                       │
│ ✓ Python in production  ...               │  ! Kubernetes gap            │
│ ✗ Kubernetes ownership  ...               │  ! Team on-call rotation     │
│                                           │                              │
│ Nice-to-haves                             │  [Was this a good match?]    │
│ ✓ Go, Terraform, AWS                      │  [Yes] [No, reason ▾]        │
└───────────────────────────────────────────┴──────────────────────────────┘
```

Interaction details:

- Evidence chips expand inline; clicking a fact scrolls the evidence rail to the quote; clicking "source" opens the original posting in a new tab with a warning if it is an external site.
- Hard blocker renders a full-width clay banner: "Blocked: role requires 5 days/week on-site in Jerusalem; your constraints allow hybrid in Tel Aviv." Actions: "Update constraints" / "Override for this job" (recorded, does not change global constraints).
- Unknown salary/visa/language are shown as "not stated" (neutral), never as a failed requirement.
- Score breakdown is always visible; no "AI score" black box. Show **potential** (what the components would give without gaps) and **ready** (the capped score). Rank jobs by ready first, then potential. A missing must-have caps ready at 49, but the UI says "Would be 93 without the Kubernetes gap" rather than silently hiding the strength.
- A user can correct a false must-have ("this isn't really required") with a note; the correction is audited and affects that job only.
- "Why this job" is deterministic prose assembled from evidence, not a free-form model claim.
- Default to the top 3 support reasons and top 2 gaps; expand for the full evidence list.

## 7. Flow: tailoring and approval

This is the trust centrepiece.

```text
Step 1 — Choose
  Base CV: [Backend base ▾]   Tone: [Concise ▾]   Length: [1 page ▾]
  Include: [✓ summary] [✓ skills] [✓ projects] [ ] references
  [Generate draft]

Step 2 — Review (split)
  ┌── CV draft ────────────────────────┐ ┌── Evidence ──────────────────┐
  │ Summary                            │ │ Claim: "Built event-driven   │
  │ Backend engineer with 8 years...   │ │ ingestion handling 40M..."    │
  │   [claim 1]                        │ │ Facts:                       │
  │ Experience                         │ │  F-12 · Acme · 2023–2025     │
  │ Acme · Senior Backend · 2023–2025  │ │  quote: "designed..."        │
  │ • Built ... 40M events/day [2]     │ │  source: CV.pdf p.2          │
  │ • Led migration ... [3]            │ │                              │
  │ Skills                             │ │ Validation: grounded ✓       │
  │ Python · PostgreSQL · Kafka        │ │                              │
  └────────────────────────────────────┘ └──────────────────────────────┘
  Tabs: Draft | Diff vs base | Claims (12) | Preview
  Warnings: 1 gap not claimed (Kubernetes) — included as "currently learning"? [No]

Step 3 — Approve & export (one deliberate action)
  ┌── Export review ───────────────────────────────────────────────────┐
  │ Export: tailored CV + cover letter for Acme                        │
  │ Files: cv-acme-v3.md/html, cover-acme-v3.md/html                   │
  │ Application: Acme — Senior Backend (shortlisted)                   │
  │ Risks: ATS asks for salary expectation; no visa sponsorship stated  │
  │ Details: payload hash 8f3c…, expires in 7 days                     │
  │ [Approve & export] [Edit draft] [Cancel]                           │
  └────────────────────────────────────────────────────────────────────┘

  → one action creates the approval, records the human decision, freezes
    the versions, writes the files, and writes the audit event
  → "Open application page" opens the sanitized ATS URL; the human submits
  → "Mark as applied" is a separate, explicit step with date/channel
```

Key behaviours:

- Editing a claim triggers revalidation on blur/save. Unsupported edits show a warning in ink + icon + clay rule (not clay text), and cannot be approved until fixed or reverted.
- The diff view gives a change summary ("Summary rewritten; 2 bullets reordered; 1 skill added from profile; no new facts").
- "Add a fact" opens the fact editor; the new fact is sourced to the user, not invented.
- If the LLM is unavailable, the deterministic draft is still generated and labelled "rules".
- Export approval expiry is visible; an expired approval cannot execute. Email/submission keep a second, separate gate.
- After export, the application shows exact files + hashes; "mark as applied" is a separate action with date/channel/confirmation. Scout records "opened", never claims "submitted" until the user asserts it.

## 8. Flow: create and track an application

1. From a job: "Start application" → choose existing tailored docs or tailor now → create application (`shortlisted`/`tailoring`).
2. Application detail:
   - Header: job, company, state pill, score, next action, deadline, "Add note".
   - Left: state timeline (events), documents sent, contacts.
   - Right: next action, follow-up date, salary expectation, source/channel.
3. State changes: a select with only legal transitions; a note is optional except for rejection/withdrawal (recommended).
4. "Applied" requires an approval record and at least one exported document; a confirmation reference field is offered.
5. Follow-up: date picker + template. Sending creates an approval, never sends directly.
6. Board view groups by state; table view supports filters and CSV export.

## 9. Flow: follow-up and worker catch-up

- Worker computes due follow-ups each hour. A due item appears in Today and the application.
- `scout worker --once` processes due items and writes `job_runs`.
- After downtime, the Today header says: "Worker was offline for 2 days. Caught up: 1 scan, 4 follow-ups, 1 brief. 2 scans coalesced." A link opens the run ledger.
- A follow-up is never silently sent. The worker creates a draft/approval; the user approves.

## 10. Flow: interview preparation

```text
Interview · Acme · Technical screen · Thu 10:00 · Zoom
[Add to calendar] [Notes] [Mark complete]

Prepare (tabs)
  Questions     24, grouped: must-have, gaps, behavioral, company, ask-them
  STAR stories  4, each linked to facts; gap warnings
  Company       research notes + sources; "what we know / what we don't"
  Mock          question → answer → self-review; optional grounded feedback

Right rail
  Role summary · top requirements · your evidence coverage · questions to ask
```

- Questions are generated from must-haves, gaps, seniority, and the posting language. Each question shows why it is likely.
- STAR stories use real facts; if the result is missing, the story says "result not recorded" and links to add evidence.
- Company research is user notes or sourced summaries; unsourced model claims are not displayed as facts.
- Post-interview: notes, sentiment, what went well, what to improve, thank-you draft → approval.

## 11. Flow: sources

- Grouped by pack: Global, Israel. Each card: name, adapter, mode badge (API / RSS / Assisted / Manual), country flags/tags, health, last run, jobs found.
- "Assisted" cards explain: "Scout will not crawl this site. It opens a search or lets you paste a job URL." Buttons: "Open search", "Paste job URL".
- "Run now" triggers a scan for that source and streams/returns a run summary.
- Add source wizard: pick adapter → fields (board token, feed URL, country, company, keywords) → compliance preview → test fetch (if API/RSS) → save.
- Health states: OK, Degraded (some failures), Needs credential, Blocked by robots, Disabled, Assisted (not an error).
- Run history table with counts and errors; no stack traces in the UI.

## 12. Settings

Sections: General, Worker, Model, Email, Privacy, About.

- Worker: enable, scan interval, brief time, follow-up interval, email interval, timezone; pause/resume; run now; last/next; run ledger.
- Model: provider (`rules` default), base URL, model, key (write-only, masked); "Test connection"; explanation of what the model may and may not do.
- Email: IMAP host/port/user/password, folder; SMTP optional; "Test"; read-only warning; no auto-send without approval.
- Privacy: data directory, export, delete, log level, "no telemetry" statement, retention of run history.
- About: version, commit, license, schema version, links to docs, source health summary.

## 13. Empty, loading, error states

| Situation | UI |
|---|---|
| No profile | Today shows a setup checklist with one primary action. |
| No sources enabled | "Add a source or load demo jobs"; explain assisted vs API. |
| Scan running | Inline progress with source, counts, elapsed; cancel is safe (adapter aborts, run marked cancelled). |
| Source failure | Per-source error card with cause category (auth, network, parse, robots, rate limit) and next step. |
| No matches | Explain thresholds and show what was filtered; offer "show all jobs". |
| Tailoring fails validation | Keep the deterministic draft; show exact claims that failed; never silently downgrade. |
| Model unavailable | Banner: "Model unavailable; deterministic draft used." |
| Approval expired | Disable execute; offer "re-request approval". |
| DB migration needed | Block writes, show backup/upgrade instructions; never half-migrate. |
| Offline | Shell loads from PWA cache; API calls fail with "Scout's local server is not running" + start command. |

## 14. Accessibility and content

- Semantic headings, landmark regions, skip link, visible focus.
- All form fields labelled; errors linked via `aria-describedby`; status messages in `aria-live`.
- Color is never the only signal: score has text verdict; health has label; evidence has icon + text.
- Contrast ≥ 4.5:1 for body text; ≥ 3:1 for large text and UI boundaries. Accent tokens are split from text-safe tokens: clay/ochre are for rules, icons, and fills, not small text. Warnings use ink text + icon + clay rule.
- Respect `prefers-reduced-motion`; no auto-playing animation.
- Copy is direct, specific, and never anthropomorphises the system ("Scout found..." is fine; "Scout believes you're a perfect fit" is not). Validation causes are plain language ("This sentence names Stripe, which isn't in your CV"), not `F-12`/`grounded`.
- No emoji as the only icon; icons have accessible names.
- Numbers and dates localized; currency/period explicit; timezone shown for interviews.
- Hebrew/English content is supported; layout uses logical properties and `dir="auto"` for user text. Hebrew-capable system font stack (`Segoe UI`, `Arial`, `Noto Sans Hebrew`, `David`) and RTL-correct posting/diff/export are P0; full UI translation/RTL chrome is P1.
- Automated token-contrast test in the web test suite; no clay/ochre body text.

## 15. Frontend component inventory

- App shell: `Rail`, `TopBar`, `MobileTabs`, `CommandPalette`, `HelpSheet`, `Toast`.
- Primitives: `Button`, `IconButton`, `Card`, `Pill`, `Tag`, `ScoreRing`, `Bar`, `Field`, `Textarea`, `Select`, `Checkbox`, `Modal`, `Drawer`, `Tabs`, `EmptyState`, `Skeleton`, `ErrorState`, `ConfirmDialog`.
- Evidence: `EvidenceChip`, `QuoteBlock`, `FactLink`, `ClaimRow`, `ValidationBadge`, `DiffView`.
- Jobs: `JobRow`, `JobCard`, `MatchPanel`, `RequirementList`, `SourceBadge`, `Salary`.
- Applications: `StatePill`, `StateSelect`, `Timeline`, `DocumentVersion`, `FollowUpList`, `ContactCard`.
- Documents: `DocumentPreview`, `ClaimRail`, `VersionList`, `ExportList`.
- Interviews: `QuestionGroup`, `StarCard`, `ResearchNote`, `MockPanel`.
- Sources: `SourceCard`, `HealthBadge`, `RunTable`, `AddSourceWizard`.
- Charts: no chart library; score bars, rings, and sparkline-free stat strips use CSS/SVG.

## 16. UX acceptance scenarios

1. A first-time user can load demo data and reach an explained job in under 10 minutes without reading docs.
2. A user can go from job detail to an approved, exported tailored CV in under 5 minutes, with the diff inspected.
3. A user can see, on one screen, why a job scored 82 and which must-have is missing.
4. A user can find the exact document version sent to an employer in two clicks from the application.
5. A user can recover from a source failure without losing other sources.
6. A user can run the app on a phone to triage and approve, even if editing is limited.
7. A keyboard-only user can complete triage, tailoring approval, and follow-up completion.
8. A screen-reader user hears score, evidence, and approval risk notes in a logical order.
