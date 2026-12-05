# 15 — Deployment and local operation (agentic)

**Status:** v2 plan; base ops in `../14-deployment-local-ops.md`.

## 1. Requirements

- Python **3.12 or 3.13** (openjiuwen `>=3.11,<3.14`; Python 3.14 will not work).
- `openjiuwen==0.1.21` (pinned), plus Scout dependencies.
- Node 22+ only to build the web UI.
- SQLite default; Postgres experimental.
- A DeepSeek API key (or a local OpenAI-compatible endpoint) for the agent.
- Optional: source credentials, IMAP/SMTP.

## 2. Install

```bash
git clone https://github.com/michaelatamuk/scout.git
cd scout
py -3.13 -m venv .venv          # Windows
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cd web && npm ci && npm run build && cd ..
scout init
scout doctor
scout serve
```

`scout doctor` checks:

- Python version <3.14;
- openjiuwen import/version;
- model config and a minimal connectivity test (optional, no prompt data);
- DeepSeek key present/decryptable;
- tool registry/skill directory;
- DB schema/migrations;
- web build;
- worker lease.

### Model configuration

```toml
[agent]
provider = "DeepSeek"
model = "deepseek-chat"          # must support tool calling
base_url = "https://api.deepseek.com"
max_iterations = 12
max_tool_calls = 20
max_tokens_per_run = 8000
daily_token_budget = 50000
timeout_seconds = 300
```

```bash
export SCOUT_LLM_API_KEY="..."
# or put it in the encrypted store via Settings; never commit it.
```

- DeepSeek's OpenAI-compatible endpoint works with `client_provider=DeepSeek`, `api_mode=chat_completions`.
- A local OpenAI-compatible endpoint can replace it by changing base URL/provider.
- Do not use a reasoner-only model for the tool loop unless it supports tool calls; use a chat model.

## 3. Running

```bash
scout serve                 # web + in-process worker + agent
scout ask "find backend roles in Tel Aviv and explain the top three"
scout agent run daily-brief
scout agent runs
scout agent show <run_id>
scout worker --once         # cron/one-shot agent goals
```

- `serve` runs the worker thread by default; `--no-worker` disables it.
- One active agent run per session; worker lease prevents duplicate goals.
- A model failure is visible; Scout does not pretend an agent run happened.

## 4. Worker goals

Scheduled kinds:

- `daily_brief` at 07:30 local;
- `scan_triage` every 6h (coalesced after downtime);
- `followup_review` hourly;
- `interview_prep` when an interview is within N days;
- `source_health` daily;
- housekeeping (trace retention, stale jobs, lease cleanup).

Catch-up policy:

- missed scans coalesce to one run with `catch_up=1`;
- every due follow-up is surfaced;
- one current brief, not stale briefs;
- agent runs created with `scheduled_for` and a ledger;
- no outbound action from the worker.

## 5. Directory layout

```
~/.scout/
  scout.db
  config.toml
  key
  files/
  exports/
  logs/
  backups/
  runtime/            # openjiuwen session/checkpoint artifacts (if any)
```

Agent traces are in SQLite; any openjiuwen session files are under `runtime/` and are included in export/delete.

## 6. Docker

```dockerfile
FROM node:22-alpine AS web
WORKDIR /app
COPY web/package*.json web/
RUN npm ci
COPY web/ web/
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SCOUT_HOME=/data
COPY pyproject.toml README.md LICENSE ./
COPY src/ src/
COPY --from=web /app/src/scout/interfaces/api/static/dist src/scout/interfaces/api/static/dist
RUN pip install --no-cache-dir .
RUN useradd -m scout && mkdir -p /data && chown -R scout /data
USER scout
VOLUME ["/data"]
EXPOSE 8765
CMD ["scout", "serve", "--host", "0.0.0.0", "--port", "8765", "--no-open"]
```

- Bind the published port to `127.0.0.1` or put it behind TLS/proxy.
- Do not bake the API key into the image; pass it at runtime.
- The image is larger because openjiuwen pulls LLM/vector dependencies; document the footprint.

## 7. Performance and cost

- Model latency dominates; stream tokens to the UI.
- Tool calls are local and fast; source scans bounded.
- Budgets: max iterations/tool calls/tokens/time; daily cap.
- Store token usage/cost per run; display in Agent console.
- A daily brief should be a few thousand tokens, not a whole job corpus.
- Truncate tool results; fetch details only when needed.

## 8. Reliability

- One agent run per session; a second request is 409 or queued.
- On restart, `running` runs are reconciled to `failed` unless their openjiuwen session is recoverable.
- `waiting` interrupts survive; resume from UI.
- Worker lease + catch-up; no duplicate outbound.
- openjiuwen version mismatch fails doctor/startup.
- SQLite WAL; one writer; Postgres experimental.

## 9. Upgrade

1. Back up.
2. Pin/upgrade openjiuwen only after the eval suite passes.
3. Run migrations.
4. `scout doctor`.
5. Re-run the scripted eval and a live DeepSeek smoke test.
6. If tool schemas changed, update prompts/skills and re-run tool-selection eval.

## 10. Troubleshooting

| Symptom | Fix |
|---|---|
| `openjiuwen not found` | Use Python 3.12/3.13 venv; `pip install openjiuwen==0.1.21` |
| Python 3.14 error | Recreate venv with 3.13 |
| `model_auth` | Check DeepSeek key/base URL; key in store/env |
| Model calls no tools | Use a tool-capable chat model; check prompt/tool schemas; run live smoke |
| Run stuck `waiting` | Resolve the interrupt; check run detail |
| `agent_lock` | Another run active; wait/cancel |
| Budget exceeded | Raise/narrow; inspect trace |
| Source blocked | Assisted link; do not bypass |
| Trace has no citations | Treat as untrusted; re-run or use tools manually |
| Worker not running | Lease/model config; `scout worker --once` |
| Docker too large | Expected with openjiuwen; use slim extras/lock |

## 11. Security checklist

- [ ] Python 3.12/3.13; openjiuwen pinned.
- [ ] Localhost + token if remote; TLS proxy.
- [ ] DeepSeek key encrypted; never logged/exported.
- [ ] Tool registry has no shell/file/browser tools.
- [ ] ConfirmInterruptRail registered on all outbound tools.
- [ ] Backups key-free; delete-all works.
- [ ] Trace retention set; export/delete tested.
- [ ] Source compliance tested; assisted never fetched.
