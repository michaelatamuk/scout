<p align="center">
  <img src="web/public/icon.svg" width="88" alt="Scout" />
</p>

<h1 align="center">Scout</h1>

<p align="center">
  <strong>Your career search, run like a mission.</strong>
</p>

<p align="center">
  Scout is a private, local-first career operator. It finds roles, explains the fit,
  drafts the application, prepares you for the interview, tracks the follow-up and
  compares the offer. You keep the judgment and the final click.
</p>

<p align="center">
  <a href="https://github.com/michaelatamuk/scout/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/michaelatamuk/scout/actions/workflows/ci.yml/badge.svg" /></a>
  <img alt="79 tests" src="https://img.shields.io/badge/tests-79-2f6f5e" />
  <img alt="Python 3.12 and 3.13" src="https://img.shields.io/badge/python-3.12%20%7C%203.13-13251f" />
  <img alt="Local-first" src="https://img.shields.io/badge/local--first-yes-d9945b" />
  <img alt="MIT license" src="https://img.shields.io/badge/license-MIT-6b7280" />
</p>

---

## The product

Most job-search tools give you more tabs. Scout gives you a smaller number of
clear missions and does the repetitive work inside them.

- **It knows what you can actually claim.** Your profile becomes a verified fact
  bank. Every CV line, cover letter and interview answer is tied to evidence, not
  invented confidence.
- **It finds roles worth your time.** First-party company boards, match scores,
  and a plain-language explanation of fit, gaps and risk.
- **It prepares the whole application.** A tailored CV, cover letter, application
  answers, follow-up timing and the exact next action.
- **It prepares you for the real interview.** A study plan built from the job's
  requirements and your gaps, official resources, spaced review, a guided study
  session, mock practice, a debrief and a thank-you draft.
- **It closes the loop after the offer.** Compare the whole package, see the
  decision deadline, draft the negotiation, and turn an accepted offer into a
  30/60/90 onboarding mission.
- **It learns from what happens.** Response rates, rejection reasons, source
  quality, claim rejections and a weekly review that tells you what to change.

## See it

| Today: the plan, not a feed | Agent run: evidence, tools, answer |
| :---: | :---: |
| ![Scout Today](docs/assets/today.jpeg) | ![Agent trace](docs/assets/agent-trace.jpeg) |

## How the search works

1. **Bring your evidence.** Import a LinkedIn export, a PDF/DOCX CV, or paste
   text. Scout proposes facts; you confirm them.
2. **Choose a mission.** Ã¢â‚¬Å“Land a senior backend role in Tel Aviv.Ã¢â‚¬Â Scout turns it
   into a durable plan with agent steps and human steps.
3. **Scout runs the safe work.** It scans sources, explains matches, drafts
   documents, builds interview prep, schedules follow-ups and records outcomes.
4. **You decide at the edge.** Exporting a document, submitting an application,
   or sending an email pauses for your explicit approval. Approval is bound to
   the exact payload.

The agent can work for a long time. It cannot quietly submit, send, or invent
experience.

## Try it in a minute

**Requirements:** Python 3.12 or 3.13. Node.js 20+ only if you want to rebuild
the web UI. A DeepSeek API key for model-written work; deterministic fallbacks
work without one.

```powershell
git clone https://github.com/michaelatamuk/scout.git
cd scout
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# Optional: model access. You can also add the key later in Settings.
$env:SCOUT_LLM_API_KEY = "sk-..."      # never commit this
$env:SCOUT_LLM_BASE_URL = "https://api.deepseek.com"
$env:SCOUT_LLM_MODEL = "deepseek-v4-flash"

# A fictional demo: profile, facts, jobs, a mission, a tailored CV and an agent run
scout init --demo
scout doctor
scout serve
```

Open **http://127.0.0.1:8765**. Everything in the demo is fictional.

To use your own search:

```powershell
scout init
scout serve
```

The first screen asks for your data. Curated public ATS boards are enabled by
default; adjust them in **Sources**. Scout binds to loopback unless you
explicitly configure otherwise.

## From your phone

Scout is local-first. To open it from another network, the included script
starts a Cloudflare quick tunnel with a password gate:

```powershell
.\scripts\serve-cloud.ps1
```

It writes a strong password and a magic-link token to
`~/.scout/cloud-access.txt`, restarts Scout with HTTP Basic Auth, and prints the
public `trycloudflare.com` URL. The URL is public; the password and token are the
gate. Stop the tunnel when you are done and never commit the credentials.

A stable hostname needs a named Cloudflare Tunnel with your own domain. That is
an account-level setup, not a code change.

## Why it feels different

**Mission, not workflow.** A mission is a goal with a plan, an owner per step,
and an event log. Today shows Scout's plan and what needs you.

**Evidence, not prose.** A generated document is a set of claims. Each claim is
linked to a stored fact and can be `grounded`, `needs_review`, or `rejected`.
Unsupported numbers and entities are blocked before export.

**Human at the edge.** The agent may research, draft, validate and propose. It may
not export a document, submit an application, or send email without a human
approval. Approval records are hash-bound to the exact payload.

**Local-first by default.** No account, no cloud sync, no telemetry. The database,
files, logs, key and exports live under `~/.scout`. Secrets are encrypted with a
local key; the API returns only a hint.

**Compliant sources.** First-party careers pages (Greenhouse, Lever, Ashby,
Workable, Comeet), RSS, optional aggregator APIs, assisted search links and manual
imports. No LinkedIn or Indeed scraping, no robots bypass, no auto-apply. Jobs
defaults to a relevant-to-me view: Israel locations and technical role families,
with foreign and non-technical roles hidden but still available under â€œAll jobsâ€.

## Where it stands

Scout is a working personal product prototype. The full loop runs locally and is
covered by **79 automated tests**; `ruff` and `mypy` are clean.

**Ready today**

- Onboarding from a LinkedIn export, PDF/DOCX CV or pasted text, with fact
  confirmation before anything is used.
- Curated public Greenhouse boards for Israel; the first verified scan found
  about 195 roles in under a minute.
- Mission autopilot with safe-step advancement and human approval stops.
- Evidence-backed CV, cover letter and interview questions with a deterministic
  fallback when no model key is configured.
- Interview study plans from requirements and gaps, official resources,
  confidence tracking, spaced review with history, a guided study session, mock
  practice, calendar export, debriefs that feed new weak topics, and thank-you
  drafts.
- Sourced company research from public APIs; no invented company facts.
- Application packages, follow-up drafts, approval-gated email outbox, local
  `.eml` inbox, optional SMTP/IMAP.
- Offer comparison across the whole package, manual FX normalization, decision
  deadlines, negotiation drafts and practice, 30/60/90 onboarding.
- Weekly review, Insights, JSON export, one-click SQLite backup, CLI restore and
  full local deletion.
- Optional Basic Auth, magic-link cookie and a Cloudflare quick-tunnel script.

**Not done yet**

- Live form submission and auto-apply are intentionally out of scope.
- Verified live SMTP delivery needs your credentials.
- A stable public hostname needs a domain and Cloudflare account.
- Push reminders while the app is closed need a web-push service.
- Scout is single-user by design; it is not a hardened multi-tenant service.

## Under the hood

<details>
<summary><strong>Architecture and stack</strong></summary>

Scout uses openjiuwen `0.1.21` `ReActAgent` with DeepSeek as the first model
provider. The agent owns the loop; a deterministic kernel owns scoring, claims,
state machines, approvals and audit.

```text
Local web UI (React + Vite) and CLI
              Ã¢â€â€š
      AgentService + ReActAgent
      mission planner Ã‚Â· career tools Ã‚Â· skills
              Ã¢â€â€š
   Application services
   matching Ã‚Â· tailoring Ã‚Â· applications Ã‚Â· interviews Ã‚Â· offers Ã‚Â· review
              Ã¢â€â€š
   Domain + evidence/approval kernel + repositories
   claims validation Ã‚Â· state machines Ã‚Â· audit Ã‚Â· payload hashes
              Ã¢â€â€š
      SQLite (default) or PostgreSQL
```

- **Backend:** Python 3.12/3.13, FastAPI, SQLite (PostgreSQL optional).
- **Frontend:** React, Vite, TanStack Query, web manifest and app icons.
- **Agent:** openjiuwen ReActAgent, tool calling, interrupts and a persistent trace.
- **Data:** local under `~/.scout`; secrets encrypted with a local key.
- **Checks:** `ruff`, `mypy`, `pytest`, and a production web build in CI.

</details>

<details>
<summary><strong>CLI</strong></summary>

```text
scout init [--demo]                 Create the database and source registry
scout serve [--no-open|--no-worker] Run the local web app
scout doctor                        Check Python, openjiuwen, DB, model, build
scout worker [--once]               Run scheduled scans, briefs and follow-ups
scout ask "goal"                    Run an open-ended agent goal
scout mission list|create|show|run  Manage missions
scout agent run|runs|show           Run and inspect the trace
scout scan [--source ID]            Scan fetchable sources
scout tailor JOB [--kind ...]       Create a document draft
scout status [--json]               Show counts and the mission plan
scout approvals list|approve|reject|execute
scout export [--dir FILE]           Write a full JSON export
scout backup [--dir FILE]           Create a consistent SQLite backup
scout restore FILE                  Restore from a Scout backup
scout delete --yes                  Delete all local Scout data
```

</details>

<details>
<summary><strong>Development</strong></summary>

```powershell
# Backend
$env:PYTHONPATH=""
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\python.exe -m pytest -q

# Frontend
cd web
npm ci
npm run build        # writes src/scout/interfaces/api/static/dist
npm run dev          # proxies /api to a running scout serve
```

`scripts/check.ps1` runs the same checks. CI runs lint, types, tests and the web
build on every push.

If an older `openjiuwen` is on `PYTHONPATH`, clear it first. Scout pins
`openjiuwen==0.1.21`; an older checkout can shadow it and break imports.

</details>

## Documentation

- [Product and architecture plan](docs/plan/v2/README.md)
- [Mission-driven agent](docs/plan/v2/18-mission-driven-agent.md)
- [Agent runtime](docs/plan/v2/06-agent-runtime.md)
- [Tool contracts](docs/plan/v2/07-tool-contracts.md)
- [Evidence and approvals](docs/plan/v2/10-evidence-approvals-hitl.md)
- [Sources and country packs](docs/plan/v2/12-sources-country-packs.md)
- [Security and privacy](docs/plan/v2/13-security-privacy-legal.md)

## License

MIT. See [LICENSE](LICENSE).





