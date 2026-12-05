# Scout

**A private, local-first career agent that actually runs the search with you.**

Scout is not a job board, a mass applier, or a chat wrapper around a form. It is a
small agentic system that owns the career loop: it plans missions, scans sources,
explains matches with evidence, drafts tailored documents, prepares interviews,
tracks follow-ups, and learns from outcomes. You keep the decisions that matter.

The agent runs on [openjiuwen](https://openjiuwen.com) `ReActAgent` with
DeepSeek as the first model provider. Everything else â€” the database, the source
adapters, the approval kernel, the API, the worker, and the web UI â€” runs on your
machine.

| Today: Scout's plan | Agent run: evidence, tools, answers |
| --- | --- |
| ![Scout Today](docs/assets/today.jpeg) | ![Agent trace](docs/assets/agent-trace.jpeg) |

```
              â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
              â”‚  Today Â· Missions Â· Agent trace Â· Jobs â€¦      â”‚
              â”‚  local web UI (React + Vite) and CLI          â”‚
              â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                                      â”‚
              â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
              â”‚  AgentService + openjiuwen ReActAgent         â”‚
              â”‚  mission planner Â· 16 career tools Â· skills   â”‚
              â”‚  HITL rails Â· run/message/tool-call trace     â”‚
              â””â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”˜
                      â”‚                              â”‚
      â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”   â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
      â”‚  Application services        â”‚   â”‚  Background worker     â”‚
      â”‚  matching Â· tailoring        â”‚   â”‚  scans Â· briefs        â”‚
      â”‚  applications Â· interviews   â”‚   â”‚  follow-ups Â· leases   â”‚
      â”‚  approvals Â· sources         â”‚   â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
      â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜               â”‚
                      â”‚                              â”‚
      â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â–¼â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
      â”‚  Domain + evidence/approval kernel + repositories          â”‚
      â”‚  claims validation Â· state machines Â· audit Â· hashes       â”‚
      â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”¬â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
                                  â”‚
                    SQLite (default) or Postgres
```

## Why it is different

- **Mission, not workflow.** A mission is a durable goal with a plan, an owner
  per step, and an event log. Today is Scout's plan, not a dashboard of forms.
  Ten of twelve core journeys are agent-owned (83%, shown live in the UI).
- **Evidence, not prose.** Every factual claim in a generated document is linked
  to a stored fact and can be `grounded`, `needs_review`, or `rejected`. Numbers
  and entities are checked against the linked facts before export.
- **Human-at-the-edge.** The agent may research, draft, validate, and propose.
  It may not export a document, submit an application, or send email without an
  explicit human approval. Openjiuwen interrupt rails pause the run; the decision
  is persisted separately as an approval record.
- **Local-first by default.** No account, no cloud sync, no telemetry. The
  database, files, logs, key, and exports live under `~/.scout`. Secrets are
  encrypted with a local key; the UI never returns them.
- **Compliant sources.** First-party boards (Greenhouse, Lever, Ashby, Workable,
  Comeet), RSS feeds, optional aggregator APIs, assisted search links, and manual
  imports. No LinkedIn or Indeed crawling, no robots bypass, no auto-apply.

## Status

Scout is an **early, working prototype**, not a product you should trust with a
live search without reviewing every action. The core loop is implemented and
tested: schema migrations, source adapters, matching, evidence-backed tailoring,
HITL approvals, missions, the API, the CLI, the worker, and the web UI. Real
browser automation for application forms and a native `SkillUseRail` integration
are intentionally out of scope for this release.

What is proven:

- `ReActAgent` + DeepSeek tool calling, including `ask_user` and resume after a
  question.
- First-run onboarding from a LinkedIn data export, PDF/DOCX or pasted text.
  The user confirms the extracted facts; the app does not show an empty cockpit.
- Curated public ATS boards for Israel (Greenhouse) with a verified first scan
  of about 195 roles in under a minute.
- Mission autopilot: the agent starts the first safe step, advances the next
  safe steps, creates a role-evaluation mission, then an application mission,
  and stops at the human approval/submit step.
- Model-written CV, cover letters and interview questions with claim validation
  and a deterministic fallback.
- Interview study plans: topics from requirements and gaps, official docs,
  practice tasks, confidence tracking, spaced review with a repeat history,
  a guided study session, mock practice, calendar
  export, a daily "study next" card, post-interview debriefs that feed new weak
  topics back into the plan, and thank-you drafts.
- Company research briefs from public APIs (Wikipedia summary, public
  discussion, job context) with citations; no invented company facts.
- Offer tracking with a deterministic package comparison (compensation, growth,
  commute, remote flexibility, risk), ranked shortlist and negotiation drafts
  with levers, decision deadlines, a manual FX rate to a base currency, and
  decline; accepting an offer creates a 30/60/90 onboarding mission.
  Negotiation practice runs with the agent; Scout never sends without approval.
- An application package with copyable answers for salary, authorization,
  notice, relocation and profile links; mock interview practice through the
  agent.
- Follow-up drafts, an approval-gated local email outbox (optional SMTP), a local
  `.eml` inbox with optional IMAP sync, match feedback, a learning summary, a
  daily token budget, and hash-bound Markdown, HTML and PDF export approvals
  with a non-agent actor check.
- Optional HTTP Basic Auth on every route, a magic-link cookie, and a
  `serve-cloud.ps1` script for a Cloudflare quick tunnel.
- A weekly review built from local records: pipeline counts, due follow-ups,
  interviews, study topics, offers and the week's priorities.
- An Insights page with the application funnel, response rate, match feedback
  reasons, per-source quality, claim rejections and concrete next changes.
- A complete JSON export (including offers, study topics, debriefs and email),
  a one-click consistent SQLite backup download, CLI restore, and full local
  data deletion via `scout delete --yes`.
- 66 automated tests across domain, adapters, API, tools, missions, worker, and
  CLI; `ruff` and `mypy` clean.

What is not done yet: live form submission, verified live SMTP delivery, native
openjiuwen skill loading (a custom `skills` tool is used instead), and a hardened
multi-user deployment. See
[roadmap](docs/plan/v2/16-roadmap-risks-open-questions.md).

## Quick start

Requirements:

- Python **3.12 or 3.13** (`openjiuwen` requires `<3.14`)
- Node.js **20+** only if you want to rebuild the web UI
- A DeepSeek API key (or another OpenAI-compatible tool-calling model later)

```powershell
git clone https://github.com/michaelatamuk/scout.git
cd scout
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# Configure the model. Either use the Settings screen later, or set:
$env:SCOUT_LLM_API_KEY = "sk-..."      # never commit this
$env:SCOUT_LLM_BASE_URL = "https://api.deepseek.com"
$env:SCOUT_LLM_MODEL = "deepseek-v4-flash"

# Create a local database and a fictional demo
scout init --demo
scout doctor
scout serve
```

Open <http://127.0.0.1:8765>. The demo seeds a profile, eight facts, three jobs,
one mission, one application, a tailored CV draft with claims, a daily brief,
and an agent run. Everything is fictional.

To use your own data, start without `--demo`:

```powershell
scout init
scout serve
```

The first screen asks for a LinkedIn data export (ZIP), a PDF/DOCX CV, or pasted
profile text. Scout extracts facts, asks you to confirm them, and starts the
first mission. Curated public ATS boards are enabled by default; adjust them in
**Sources**. The worker then advances safe mission steps until a human approval
or a submit step. The web server binds to loopback by default. If you bind to a
non-loopback host, Scout requires a `SCOUT_API_TOKEN` of at least 32 characters.

### Access from outside your Wi-Fi

Scout is local-first. If you want to open it from another network, use a
Cloudflare quick tunnel with the built-in password gate:

```powershell
.\scripts\serve-cloud.ps1
```

The script generates a strong password and a magic-link token under
`~/.scout/cloud-access.txt`, restarts Scout with HTTP Basic Auth on every route,
and prints the public `trycloudflare.com` URL. You can open the app with the
password or with `https://<tunnel-host>/?access=<token>`; the token sets a
secure cookie and avoids the Basic Auth prompt. The URL is public; the password
and token are the gate. Use it on a trusted device, stop the tunnel when you are
done, and do not commit the credentials. For a stable hostname, use a named
Cloudflare Tunnel with Cloudflare Access instead.

### CLI

```text
scout init [--demo]                 Create the database and source registry
scout serve [--no-open|--no-worker] Run the local web app
scout doctor                        Check Python, openjiuwen, DB, model, build
scout worker [--once]               Run scheduled scans, briefs, follow-ups
scout ask "goal"                    Run an open-ended agent goal
scout mission list|create|show|run  Manage missions
scout agent run|runs|show           Run and inspect the trace
scout scan [--source ID]            Scan fetchable sources
scout tailor JOB [--kind ...]       Create a document draft
scout status [--json]               Show counts and the mission plan
scout approvals list|approve|reject|execute
scout export [--dir FILE]           Write a full JSON export
scout backup [--dir FILE]           Consistent SQLite backup
scout delete --yes                  Delete all local Scout data
```

## How a mission works

1. **You state a goal.** â€œLand a senior backend role in Tel Aviv and apply
   carefully.â€ Scout creates a mission and a plan with agent and human steps.
2. **Scout plans and executes safe steps.** It reads context, searches sources,
   scores jobs, explains must-have gaps, and proposes the next move.
3. **Scout asks when information is missing.** The `ask_user` rail pauses the
   run with structured questions. Answers are keyed by question text and the
   same run resumes on the persistent event loop.
4. **Outbound steps interrupt.** Exporting a CV, submitting an application, or
   sending email becomes an approval request. The tool does not execute.
5. **You decide.** Approve, reject, or edit. Approval records are hash-bound to
   the exact payload, so a changed payload cannot reuse an old approval.
6. **Scout records the outcome** and uses it in the next daily brief.

The live coverage endpoint reports the split honestly:

```text
GET /api/agent/coverage
{"percent": 83, "agent_owned": 10, "total": 12, ...}
```

Human-only by design: final submission, legal/immigration decisions, and
irreversible data deletion.

## Agent tools

| Tool | What it does | Outbound? |
| --- | --- | --- |
| `context_get` | Profile, preferences, counts, active missions, suggestions | no |
| `missions` | List, create, update, plan, complete steps | no |
| `jobs_search` | Search stored jobs with match scores | no |
| `jobs_get` | Full job detail, requirements, application | no |
| `match_explain` | Evidence-backed match explanation and gaps | no |
| `facts_list` | Read the verified fact bank | no |
| `skills` | Load one career playbook from `agent/skills/` | no |
| `sources` | Health, scan, assisted search links | no |
| `documents_compose` | Draft a CV or cover letter with claims | no |
| `documents_validate` | Re-check claim grounding and required sections | no |
| `approvals` | List and read approval requests | no |
| `applications` | Application state and follow-ups | no |
| `interviews_prepare` | Questions, STAR stories, research prompts | no |
| `brief_publish` | Publish Today's brief | no |
| `mission_step_complete` | Mark an agent step done | no |
| `documents_export` | Export approved files | **yes, interrupt** |

`applications_submit` and `email_send` are in the outbound set for future
adapters; the current release never submits forms or sends mail automatically.

## Safety model

- **No secret leakage.** Keys are read from `SCOUT_LLM_API_KEY` or the encrypted
  store. The API returns only a hint and timestamp. `.env`, databases, keys,
  exports, CVs, and personal documents are git-ignored.
- **No outbound action without a human.** `ConfirmInterruptRail` pauses the
  runtime; the approval service refuses agent actors and binds decisions to a
  payload hash.
- **No fabricated experience.** Claims cite facts; unsupported numbers and
  names are rejected. Tailoring never invents employers, titles, dates, metrics,
  languages, or authorization.
- **No hostile URLs.** Source fetches resolve and block loopback, private,
  link-local, and metadata addresses.
- **No dark patterns.** Assisted sources open a search the human can review;
  they do not scrape. There is no auto-apply and no mass messaging.
- **Auditable by default.** Runs, messages, tool calls, interrupts, approvals,
  source runs, and audit events are stored locally.

This is a personal tool, not a multi-tenant service. Do not expose it to the
internet. See [SECURITY.md](SECURITY.md).

## Development

```powershell
# Backend checks
$env:PYTHONPATH=""
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\python.exe -m pytest -q

# Frontend
cd web
npm ci
npm run build        # writes src/scout/interfaces/api/static/dist
npm run dev          # proxy to a running scout serve
```

`scripts/check.ps1` runs the same checks. CI runs lint, types, tests, and the
web build on every push.

If you have an older `openjiuwen` on `PYTHONPATH`, clear it first. The project
pins `openjiuwen==0.1.21`; an older 0.1.19 checkout can shadow it and break
imports.

## Documentation

- [Product and architecture plan](docs/plan/v2/README.md)
- [Mission-driven agent](docs/plan/v2/18-mission-driven-agent.md)
- [Agent runtime](docs/plan/v2/06-agent-runtime.md)
- [Tool contracts](docs/plan/v2/07-tool-contracts.md)
- [Evidence and approvals](docs/plan/v2/10-evidence-approvals-hitl.md)
- [Sources and country packs](docs/plan/v2/12-sources-country-packs.md)
- [Security and privacy](docs/plan/v2/13-security-privacy-legal.md)

The parent `docs/plan/` folder is the superseded deterministic plan, kept for
market and source research.

## License

MIT. See [LICENSE](LICENSE).

