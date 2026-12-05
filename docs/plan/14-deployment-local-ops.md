# 14 — Deployment and local operation

**Status:** planning baseline
**Default:** one user, one laptop, localhost, SQLite, files under `~/.scout`
**Optional:** small home server, Postgres, systemd/Task Scheduler, Docker

## 1. Requirements

- Python 3.12 or newer (tested on 3.12, 3.13, 3.14).
- Node.js 22+ only to build the web UI or for development. The installed Python package ships a prebuilt UI.
- SQLite is bundled with Python. No database server required.
- Optional: `psycopg[binary]` for Postgres, `cryptography` is a runtime dependency for secrets.
- OS: Windows 10/11, macOS 13+, Linux (x86_64/arm64).

## 2. Install

### From source (development)

```bash
git clone https://github.com/michaelatamuk/scout.git
cd scout
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cd web && npm ci && npm run build && cd ..
scout init
scout serve
```

`scout serve` prints the local URL and opens the browser unless `--no-open`. The default is `http://127.0.0.1:8765`.

### From a wheel

```bash
python -m pip install scout-career-0.1.0-py3-none-any.whl
scout init
scout serve
```

The wheel includes the built UI and migrations. It does not require Node at runtime.

### Demo first

```bash
scout init --demo
scout serve
```

Demo data is labelled and can be removed from Settings → Privacy → "Remove demo data". It is the fastest way to evaluate the workflow without configuring a source or uploading a real CV.

## 3. First-run checklist

1. `scout doctor` — checks Python, data directory, DB schema, write access, web build, worker lease, source health, AI provider.
2. `scout init` — creates `SCOUT_HOME` (default `~/.scout`), DB, key, config, dirs, source registry.
3. Import a CV in the UI (Profile → Import) or `scout import-cv path/to/cv.pdf` (P1; the UI is the primary path).
4. Review extracted facts; accept/edit. Nothing is saved as a fact until accepted.
5. Set preferences and constraints.
6. Configure at least one source:
   - API: add a Greenhouse/Lever/Ashby/Workable board token, or a Comeet company UID/token.
   - RSS: add a feed URL.
   - Credentialed: add Adzuna/Jooble/Careerjet keys.
   - Assisted: use the search link and paste a job URL.
   - Demo: `scout init --demo` or Settings → "Load demo jobs".
7. Run `scout scan` (or Sources → Run now).
8. Open Today. Triage, tailor, approve.

## 4. Commands

```text
scout init [--home PATH] [--demo] [--force]
scout serve [--host 127.0.0.1] [--port 8765] [--no-open] [--no-worker]
scout worker [--once] [--interval 15]
scout scan [--source SLUG] [--all] [--json]
scout import <url> [--description FILE] [--json]
scout tailor <job-url-or-id> [--kind cv|cover_letter|both] [--base CV_ID] [--json]
scout status [--json]
scout export [--dir DIR] [--format json|zip|md]
scout approvals list|approve <id>|reject <id> [--note TEXT]
scout doctor [--json]
scout backup [--dir DIR]
scout --version
```

Exit codes: `0` success, `1` general/usage, `2` not found, `3` state/approval violation, `4` config, `5` blocked (compliance/SSRF/robots), `130` interrupted. `--json` prints a single JSON object/array and no human text on stdout; errors go to stderr as JSON when `--json` is set.

## 5. Directory layout

```
~/.scout/                      # SCOUT_HOME; override with --home or SCOUT_HOME
  scout.db                     # SQLite (WAL files alongside)
  config.toml
  key                          # Fernet key, 0600 on POSIX
  files/<sha256>/<name>        # uploaded CVs, attachments
  exports/<yyyy>/<mm>/<doc>/   # generated documents and bundles
  backups/
  logs/scout.log
```

Set `SCOUT_HOME` to a synced/encrypted location if desired. Do not put it in a public repository. `.gitignore` excludes `data/`, `*.db`, `exports/`, `files/`, `.env`, `*.key`.

## 6. Running the worker

### In-process (default)

`scout serve` starts the worker thread if `worker.enabled=true`. The worker holds a DB lease; a second worker process will not duplicate work. The API shows its status and lets you pause/resume/run-now. **Default deployment is one process.** Do not run a long web scan and `worker --once` at the same time; the lease prevents overlapping worker runs, but SQLite has a single writer.

### Separate process

```bash
scout worker
```

Use this when the web server is not always running, or when you want the worker to restart independently.

### Cron / Task Scheduler (catch-up-friendly)

The worker is designed to be run periodically rather than kept alive:

- **Linux/macOS (cron):**

```cron
*/15 * * * * cd /home/me/scout && .venv/bin/scout worker --once >> ~/.scout/logs/cron.log 2>&1
```

- **Windows Task Scheduler:** create a task that runs every 15 minutes:

```text
Program:   C:\path\to\scout\.venv\Scripts\scout.exe
Arguments: worker --once
Start in:  C:\path\to\scout
```

`--once` computes due work since the last successful run, executes it once, records catch-up, and exits. It renews the lease between sources. Overlapping runs are prevented by the lease. If the machine was off, the next run catches up. For a laptop, the in-process worker during `serve` is usually enough; cron is for a machine that is always on.

### systemd (home server)

```ini
# /etc/systemd/system/scout.service
[Unit]
Description=Scout personal career agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=scout
WorkingDirectory=/home/scout/scout
EnvironmentFile=/etc/scout/scout.env
ExecStart=/home/scout/scout/.venv/bin/scout serve --host 0.0.0.0 --port 8765 --no-open --no-worker
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths=/home/scout/.scout

[Install]
WantedBy=multi-user.target
```

Run the worker separately:

```ini
# /etc/systemd/system/scout-worker.service
[Unit]
Description=Scout worker
After=network-online.target

[Service]
Type=simple
User=scout
WorkingDirectory=/home/scout/scout
Environment=SCOUT_HOME=/home/scout/.scout
ExecStart=/home/scout/scout/.venv/bin/scout worker
Restart=on-failure
```

For a LAN/home-server deployment, put Scout behind a reverse proxy with HTTPS (Caddy/nginx/Tailscale) and keep the bearer token secret. Do not expose it directly to the public internet.

## 7. Docker (optional)

The reference repos ship a multi-stage Dockerfile. Scout's is deliberately simple:

```dockerfile
# deploy/Dockerfile
FROM node:22-alpine AS web
WORKDIR /app
COPY web/package*.json web/
RUN npm ci
COPY web/ web/
COPY src/scout/interfaces/api/static/ src/scout/interfaces/api/static/
RUN npm run build

FROM python:3.12-slim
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
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8765/api/health')"
CMD ["scout", "serve", "--host", "0.0.0.0", "--port", "8765", "--no-open"]
```

```bash
docker build -f deploy/Dockerfile -t scout .
docker run --rm -p 127.0.0.1:8765:8765 -v scout-data:/data \
  -e SCOUT_API_TOKEN="$(openssl rand -hex 32)" scout
```

The container is single-user. Do not publish the port publicly without a proxy and TLS. The worker runs in-process; set `--no-worker` and run a second container/command when you need separation.

## 8. Postgres (optional)

```bash
python -m pip install 'scout-career[postgres]'
export SCOUT_DATABASE_URL='postgresql://scout:secret@localhost:5432/scout'
scout init
scout serve
```

- The same migrations run; placeholders are translated.
- Backups use `pg_dump` (documented command) instead of the SQLite backup API.
- Postgres is for a home server or a user who already runs it. It is not a requirement, and SQLite remains the default.
- Tests: `SCOUT_TEST_POSTGRES=postgresql://... pytest -m postgres`.

## 9. Backup and restore

### SQLite

```bash
scout backup                 # writes backups/scout-YYYYMMDD-HHMMSS.db + manifest.json
```

The backup uses SQLite's online backup API while holding the write lock; the manifest lists file hashes for the data directory. By default the encryption key is **not** copied, so a stolen backup cannot decrypt source/email/model secrets. Copy the backup directory to another disk. Restore:

1. Stop Scout.
2. Move the current `SCOUT_HOME` aside.
3. Restore `scout.db` and the `files/`, `exports/`, `key` from the backup.
4. Start Scout; `scout doctor` verifies schema and file hashes.

A backup without `key` cannot decrypt secrets; the user re-enters credentials. This is intentional.

### Postgres

```bash
pg_dump --format=custom "$SCOUT_DATABASE_URL" > scout.dump
pg_restore --clean --if-exists -d "$SCOUT_DATABASE_URL" scout.dump
```

Files still live under `SCOUT_HOME`; back them up too.

## 10. Upgrades

1. Read `CHANGELOG.md` for migrations/breaking changes.
2. Back up (`scout backup`).
3. `pip install --upgrade scout-career` (or pull + rebuild).
4. Start; migrations run automatically under a writer lock. If a migration checksum changed, startup refuses and prints the exact file — never auto-rewrites.
5. `scout doctor` verifies.
6. If downgrade is needed, restore the backup; there is no automatic down-migration.

Migration policy: forward-only, one concern per file, no edits after release, checksum recorded. The initial schema is `0001_initial.sql`.

## 11. Logs and health

- `~/.scout/logs/scout.log` (rotating, 5 MB × 3) and stderr.
- `scout status --json` / `GET /api/health` / `GET /api/ready`.
- Worker status and source health in the UI.
- Log level: `SCOUT_LOG_LEVEL=DEBUG|INFO|WARNING`.
- No PII in logs; debug may include IDs, never CV text or secrets.

## 12. Performance expectations

- Fresh start < 2 s on an SSD; first paint < 1.5 s local.
- 500 jobs normalize + match < 30 s with rules (no model).
- Tailor (rules) < 500 ms; model call bounded by a 60 s timeout.
- SQLite handles tens of thousands of jobs; indexes on status/posted, company, fingerprint.
- Worker scan runs sequentially per source; sources are isolated. A slow source does not block others beyond its timeout.

## 13. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `database is locked` | Another process holds a write; wait/retry, ensure one worker; check `scout doctor`. |
| `no such table` / schema mismatch | Migration failed or old DB; backup and re-run; check logs. |
| Web page blank | Built UI missing; run `npm run build` or install the wheel; `/api/health` still works. |
| Source returns 401/403 | Missing/wrong credential; set it in Settings → Secrets; check the source notes. |
| Source returns 429 | Rate limit; Scout backs off; lower `rate_limit_per_minute`, run later. |
| Robots disallow | Access mode is wrong; switch to assisted or disable. Scout will not bypass. |
| Tailoring validation fails | The draft contains an unsupported claim; open the claim rail, fix/revert; do not approve. |
| Approval expired | Request a new approval; the payload/document version must be current. |
| Worker not running | `worker.enabled`, lease held by another process, or crashed; check status; `scout worker --once`. |
| Wrong local time for brief | Set `worker.timezone` (IANA) and restart; times are stored UTC. |
| Port in use | `scout serve --port 8766` or stop the other process. |
| Remote access fails | Bind host, token, proxy/TLS; check `Origin`/auth; do not disable auth. |
| Postgres driver missing | `pip install 'scout-career[postgres]'`; check `SCOUT_DATABASE_URL`. |

## 14. Operational security checklist

- [ ] `SCOUT_HOME` is on an encrypted disk or protected user account.
- [ ] Localhost bind unless a token + TLS proxy are configured.
- [ ] `SCOUT_API_TOKEN` is random, stored in a password manager, not in shell history.
- [ ] Source credentials are per-source and rotated when a source changes.
- [ ] Backups are encrypted/protected and tested.
- [ ] No CVs, exports, DBs, keys, or `.env` files in git.
- [ ] `scout export` works and the user knows where the data is.
- [ ] `scout doctor` is clean after upgrades.
- [ ] The worker is scheduled/awake and catch-up is verified after a reboot.
