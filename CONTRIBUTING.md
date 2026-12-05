# Contributing to Scout

Scout is a local-first personal career agent. Contributions are welcome, but the
project has a few hard rules that protect the person using it.

## Ground rules

1. **No secrets, CVs, or personal data in the repository.** Do not commit `.env`,
   API keys, databases, exports, backups, logs, PDFs, DOCX files, or real profile
   data. Demo data must stay fictional.
2. **No outbound action without a human approval.** Any new tool that exports,
   submits, sends, shares, deletes, or changes an external system must be added
   to the outbound set and the interrupt path. Do not bypass the approval kernel.
3. **No fabricated claims.** Generated text must remain grounded in stored facts.
   If a feature makes a factual statement about a person, job, or company, it
   needs a citation or an explicit “not verified” marker.
4. **No scraping that violates a source.** Do not add LinkedIn, Indeed, or any
   adapter that bypasses robots, authentication, rate limits, or terms. Assisted
   search links and official APIs only.
5. **Keep the agent in charge.** Deterministic code is for guardrails and tools:
   validation, scoring, state machines, approvals, audit. Do not move the core
   career loop back into a hard-coded workflow.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cd web
npm ci
npm run build
cd ..
scout init --demo
scout doctor
```

Python 3.12 or 3.13 is required because `openjiuwen` does not support 3.14 yet.
If a global `PYTHONPATH` points at another openjiuwen checkout, clear it before
running commands:

```powershell
$env:PYTHONPATH=""
```

## Tests and checks

Run the full local gate before opening a pull request:

```powershell
$env:PYTHONPATH=""
.\scripts\check.ps1
```

Or individually:

```powershell
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\mypy.exe
.\.venv\Scripts\python.exe -m pytest -q
cd web && npm run build
```

Tests use temporary, isolated Scout homes. They must not call the network or a
live model. Mark live tests with `@pytest.mark.live`; they are excluded by
default. Do not add a test that reads the developer's real `~/.scout`.

## Architecture

- `src/scout/domain/` — pure rules: matching, normalization, claims, approvals,
  application state, URL safety. Keep it framework-free.
- `src/scout/store/` — SQLite/Postgres access, migrations, repositories.
- `src/scout/adapters/` — HTTP, robots, source adapters, email. Network access
  lives here.
- `src/scout/application/` — use cases shared by API, CLI, and worker:
  missions, sources, matching, tailoring, applications, interviews, demo.
- `src/scout/agent/` — openjiuwen runtime, tools, prompts, skills. The agent
  loop and HITL rails live here.
- `src/scout/interfaces/` — FastAPI app, CLI, static web build.
- `src/scout/worker/` — scheduled agent work with a lease and catch-up.
- `web/` — React 19 + Vite UI. Build output is written into the Python package.

## Adding a source adapter

1. Implement the adapter interface in `src/scout/adapters/sources/`.
2. Register it in `registry.py`.
3. Add a fixture under `tests/fixtures/` and a unit test with a fake HTTP client.
4. Add the source pack entry only if it is compliant and documented.
5. Never add credentials to code or fixtures.

## Adding a skill

Create `src/scout/agent/skills/<name>/SKILL.md` with clear instructions and a
short checklist. Skills are loaded by the custom `skills` tool; keep them small
and task-specific.

## Adding an agent tool

1. Define a valid function name (underscores, no dots) and a JSON schema.
2. Record every call through the run trace (`_make` already does this).
3. Return `{"ok": true, "data": ...}` or let the wrapper return a structured
   error. Do not raise through the tool boundary.
4. Add a test that invokes the tool against a demo context.
5. If the tool can cause an outbound side effect, add it to `OUTBOUND_TOOLS` and
   document the approval payload.

## Pull request checklist

- [ ] `ruff`, `mypy`, and `pytest` pass.
- [ ] Web build passes if the UI changed.
- [ ] No secrets, personal data, databases, or generated exports included.
- [ ] New outbound behavior is approval-gated and tested.
- [ ] New claims paths are evidence-checked.
- [ ] Documentation updated when behavior changes.
- [ ] Commit messages explain the change and its risk.

## Reporting bugs

Open a GitHub issue with the Scout version, Python version, operating system,
the command or UI action, and the relevant non-secret log excerpt. Do not paste
API keys, CV text, or personal data. For security issues, follow
[SECURITY.md](SECURITY.md) instead of opening a public issue.
