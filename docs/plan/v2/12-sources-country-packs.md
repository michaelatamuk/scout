# 12 — Sources and country packs (agentic)

**Status:** v2 plan; source research and compliance detail in `../09-sources-country-packs.md`.

## 1. What changes

The registry, adapters, normalization, dedupe, and Israel pack are unchanged. The agent gets tools over them:

- `sources.list`, `sources.health`, `sources.scan`, `sources.test`, `sources.propose_config`, `sources.search_link`, `jobs.import_url`.
- The agent can decide what to scan, diagnose failures, and propose fixes.
- The agent cannot bypass the compliance model; tools enforce it.

## 2. Compliance is inside the tool

| Tool | Enforcement |
|---|---|
| `sources.scan` | Only `api`/`rss`, enabled, non-assisted; robots/rate/timeout; one source failure isolated. |
| `jobs.import_url` | SSRF guard; robots for HTML; `allow_manual_fetch=false` for LinkedIn/Indeed/restricted hosts → store URL + user text only, zero outbound calls. |
| `sources.test` | Read-only; no DB writes; credentials never returned; no bypass. |
| `sources.propose_config` | Proposal only; user approves; no silent access expansion. |
| `sources.search_link` | Assisted only; template/host validation; no fetch. |

The model never sees a "fetch anything" tool. There is no generic HTML crawler, browser automation, proxy rotation, or CAPTCHA handling.

## 3. Agent source workflow

**Daily scan:**
1. `sources.health` → identify enabled fetchable sources, credentials missing, robots blocks.
2. `sources.scan` for healthy fetchable sources (bounded).
3. Normalize/dedupe (tool internals).
4. `jobs.search`/`match.explain` for candidates.
5. Report source health and coverage honestly; assisted sources are "opens a search", not failures.

**Source repair:**
1. Diagnose category: auth, network, parse, robots, rate, config.
2. `sources.test` with a safe config.
3. `sources.propose_config` with a reason; user approves.
4. Never switch to scraping to "fix" a blocked source; propose assisted.

## 4. Israel pack

The IL pack remains:

- Assisted: AllJobs, Drushim, JobMaster, JobNet, Janglo, Nefesh B'Nefesh, LinkedIn, Indeed.
- API/credentialed: Comeet (company UID/token), GeekTime RSS (disabled; news not jobs).
- Manual: Facebook/Telegram groups.
- ATS/company: Greenhouse/Lever/Ashby/Workable via board config.
- First-run: demo jobs + Paste job link; assisted labels; no empty Today.

The agent must state the coverage honestly: "I can scan your configured ATS boards; for AllJobs/Drushim I can open a search or import a link you paste."

## 5. Source tool output

```json
{
  "ok": true,
  "data": {
    "source": "greenhouse-acme",
    "status": "ok",
    "fetched": 24,
    "inserted": 6,
    "updated": 18,
    "duplicates": 2,
    "errors": []
  },
  "citations": [{"type":"source","id":"src_...","url":"..."}]
}
```

Errors: `source_auth`, `source_rate`, `source_blocked`, `source_parse`, `source_config`, `assisted_source`, `credential_missing`.

## 6. Country-pack model (unchanged)

- YAML packs: countries, cities/aliases, languages, currency, salary periods, source entries, notes.
- Normalization uses pack city aliases and Hebrew/English cues.
- Adding a country is data + adapters, not a workflow fork.
- Agent prompt includes the active pack and its compliance notes.

## 7. Tests

- Assisted source: `sources.scan` refuses; `sources.search_link` returns URL; no HTTP.
- Restricted host: `jobs.import_url` with no description refuses; with description stores text and makes zero HTTP calls.
- Robots disallow: scan fails with `source_blocked`; no insert.
- Credential missing: actionable error; no secret in trace.
- Dedupe: same job from two sources merges; aliases prevent re-insert.
- IL/global normalization: Hebrew, salary, remote, language, visa.
- Agent prompt: source-compliant behavior; no fabricated coverage.

## 8. Legal note

The agent must not be instructed to "find everything on LinkedIn". The tool returns an assisted link and the skill explains why. This is a product constraint, not a limitation to be optimized away.
