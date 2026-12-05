# 09 — Source adapter design and country-pack model

**Status:** planning baseline
**Research date:** 2026-12-05
**Principle:** discovery is a registry of permissioned adapters, not a crawler. Compliance is part of the type system.

## 1. Why a registry

The job market is not one API. It is public ATS endpoints, national boards, niche feeds, email alerts, company career pages, and links a person pastes by hand. A hardcoded source list would make Scout Israeli-only, brittle, and legally careless. The registry models:

- **what** a source is (adapter type, board token/feed URL),
- **where** it applies (countries, cities, languages, pack),
- **how** Scout may access it (API, RSS, email, assisted, manual),
- **what** the compliance posture is,
- **how healthy** it is,
- **who** configured it and with which credential reference.

The country pack is a curated bundle of registry entries plus locale metadata. Country is a filter and a pack selection, not a workflow branch.

## 2. Adapter contract

```python
# adapters/sources/base.py
@dataclass(frozen=True, slots=True)
class RawJob:
    external_id: str
    title: str
    company: str
    url: str
    apply_url: str = ""
    location: str = ""
    description_html: str = ""
    description_text: str = ""
    posted_at: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str = ""
    salary_period: str = ""
    employment_type: str = ""
    remote_hint: str = ""
    language: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

@dataclass(frozen=True, slots=True)
class FetchContext:
    source: SourceRecord
    client: HttpClient
    robots: RobotsCache
    now: datetime
    max_jobs: int = 500
    secrets: SecretReader
    logger: Logger

class SourceAdapter(Protocol):
    adapter_type: ClassVar[str]
    supported_modes: ClassVar[frozenset[str]]
    def fetch(self, ctx: FetchContext) -> FetchResult: ...
    def validate_config(self, config: dict[str, Any]) -> None: ...

@dataclass(frozen=True, slots=True)
class FetchResult:
    jobs: list[RawJob]
    partial: bool = False
    etag: str = ""
    last_modified: str = ""
    errors: list[str] = field(default_factory=list)
```

The adapter only fetches and maps. It does not write to the database, score jobs, send notifications, or decide dedupe. A single bad item is recorded in `errors` and does not abort the source; a source can return `partial=True`. Those belong to `application/sources.py` and `domain/normalize.py`.

**Normalization** (`domain/normalize.py`) receives a `RawJob` + source + pack and returns a `NormalizedJob`:

- clean HTML to text (stdlib parser; preserve line breaks and bullets);
- infer country from source tags, location text, and pack;
- infer city from a pack city table plus aliases;
- detect remote/hybrid/onsite and employment type;
- detect seniority from title and "years" phrases;
- parse salary (range, currency, period) in ILS/USD/EUR/GBP;
- detect language requirements (Hebrew/English and level);
- detect visa/work-authorization signals;
- extract requirements and signals (delegated to the matching extractor, stored as job requirements);
- compute canonical key and fuzzy fingerprint.

Every normalized field is a best effort with a confidence; unknown is a valid value. The UI never presents an inference as a posting fact without a quote.

## 3. Access modes and compliance classes

| Mode | Meaning | Scheduling | Robots | Example |
|---|---|---|---|---|
| `api` | Official/public JSON API | Allowed | N/A (API terms) | Greenhouse, Lever, Ashby |
| `rss` | Public RSS/Atom/JSON Feed | Allowed | Checked | Company blog/jobs feed |
| `email` | User's own email alerts, read-only | Allowed | N/A | AllJobs/Drushim alert emails via IMAP |
| `assisted` | Scout creates a search link; the user opens it and pastes a job URL | Never auto-fetched | N/A | LinkedIn, Indeed, AllJobs, Drushim, JobMaster, JobNet |
| `manual` | User provides URL + optional text | Never auto-fetched | Checked for the one URL | Facebook/Telegram post, a friend's link |

Compliance values:

- `allowed`: API/RSS with terms that permit this use; still rate-limited.
- `credentialed`: API requires a key/affiliate ID; configured by the user.
- `assisted`: no automated access; the user is the fetcher.
- `manual`: one-off user action.

Validation rule: `mode=assisted` ⇒ `compliance=assisted`; `mode=manual` ⇒ `compliance=manual`; `mode=api|rss` ⇒ `compliance in {allowed, credentialed}`. A source cannot be `enabled` for scheduled fetch if its compliance is `assisted`/`manual`.

The registry does not offer a "scrape" mode. There is no HTML job-board crawler, no browser automation, no proxy rotation, no CAPTCHA handling.

**Manual import guard:** each source config includes `allow_manual_fetch` (default `true` for company/ATS/manual sources; `false` for LinkedIn, Indeed, and any host whose terms forbid retrieval). When `false`, pasting a URL stores the URL and user-provided description only; Scout makes **zero** outbound requests. The manual importer checks the source by host; if no source matches, it may fetch only a generic public URL under the normal robots/SSRF policy.

## 4. Fetch policy (central, non-bypassable)

All non-assisted HTTP goes through `adapters/http.py`:

- `User-Agent: Scout/0.1 (personal job search; +https://github.com/michaelatamuk/scout)`; configurable contact.
- Timeouts: connect 10 s, read 20 s; total 30 s.
- Max response size: 5 MB (JSON/XML), 3 MB (HTML for manual import).
- Max jobs per source: default 500, configurable.
- Per-host rate limit: default 1 request/second, lower if `Crawl-delay` says so; token bucket, no bursting.
- Retries: only on 429/5xx/network, max 2, exponential backoff with jitter; honor `Retry-After`.
- `robots.txt` checked for every HTML/manual fetch and any RSS/API path where the host publishes rules. Cache per host for 24h. Disallow ⇒ skip and record `blocked`.
- Redirects: max 3; re-check scheme/host; no redirect to private IPs for manual import.
- Conditional requests: store `ETag`/`Last-Modified` per source and send `If-None-Match`/`If-Modified-Since`; 304 is a successful empty run.
- Compression accepted; decompressed size capped.
- Never log response bodies, credentials, or full URLs with query tokens.

## 5. Seeds: global registry

These entries ship in `resources/packs/global.yaml`; all are disabled until configured (except a demo fixture source).

| Slug | Adapter | Mode | Compliance | Config | Notes |
|---|---|---|---|---|---|
| `greenhouse` | `greenhouse` | api | allowed | `board_token` | `https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` |
| `lever` | `lever` | api | allowed | `site` | `https://api.lever.co/v0/postings/{site}?mode=json` |
| `ashby` | `ashby` | api | allowed | `board` | `https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true` |
| `workable` | `workable` | api | allowed | `account` | `https://apply.workable.com/api/v1/widget/accounts/{account}?details=true` |
| `comeet` | `comeet` | api | credentialed | `company_uid`, `token` | `https://www.comeet.com/careers-api/2.0/company/{uid}/positions?token={token}` |
| `rss` | `rss` | rss | allowed | `feed_url`, `company`, `country` | RSS 2.0/Atom/JSON Feed; job-like items only if configured |
| `adzuna` | `adzuna` | api | credentialed | `country`, `what`, `where`, `app_id`, `app_key` | Adzuna country coverage varies; Israel not assumed |
| `jooble` | `jooble` | api | credentialed | `keywords`, `location`, `api_key` | `POST https://jooble.org/api/{key}` |
| `careerjet` | `careerjet` | api | credentialed | `locale`, `keywords`, `location`, `affid` | `https://public.api.careerjet.net/search` |
| `manual` | `manual` | manual | manual | — | User-pasted URL/description |
| `email-alerts` | `email` | email | allowed | `folder`, `query`, `sender_hints` | Optional IMAP; read-only |

Adapters are intentionally thin:

- **Greenhouse**: paginate `jobs` if `meta.total` exceeds page size; `content=true` gives HTML; map `id`, `title`, `company_name`, `absolute_url`, `location.name`, `updated_at`, `metadata`.
- **Lever**: array of postings; `categories.location`, `categories.commitment`, `descriptionPlain`, `description`, `lists`, `createdAt` (epoch ms); `hostedUrl`/`applyUrl`.
- **Ashby**: `jobs[]`; `location`, `secondaryLocations`, `employmentType`, `descriptionHtml`/`descriptionPlain`, `publishedAt`, `isRemote`, `compensation` when included; `jobUrl`/`applyUrl`.
- **Workable**: `jobs[]`; `title`, `shortcode`, `url`, `location`, `description`, `requirements`, `created_at`; map `shortcode` as external ID.
- **Comeet**: `positions[]`; map `uid`, `name`, `company_name`, `location`, `url`, `details`, `employment_type`; token comes from the source secret.
- **RSS/Atom/JSON Feed**: stdlib `xml.etree` + `json`; map title/link/description/pubDate/guid; if the feed is not job-like (no title/url), skip item. Never fetch article bodies automatically.
- **Adzuna**: `results[]`; `title`, `company.display_name`, `location.display_name`, `redirect_url`, `description`, `created`, `salary_min/max`, `contract_time`.
- **Jooble**: `jobs[]`; `title`, `company`, `location`, `link`, `snippet`, `updated`, `salary`.
- **Careerjet**: `jobs[]`; `title`, `company`, `locations`, `url`, `description`, `date`, `salary_min/max`, `salary_currency_code`.
- **Assisted**: no `fetch`; `search_url` from a template + role/city/remote/language. If the user pastes a URL, it goes through the manual importer.
- **Manual**: `fetch` only for the exact user URL, with robots and SSRF checks; prefer JSON-LD `JobPosting`; otherwise keep the URL and the pasted text.

### Adapter status for the first release

| Adapter | Implementation | Test |
|---|---|---|
| Greenhouse | Real API | Fixture + contract |
| Lever | Real API | Fixture + contract |
| Ashby | Real API | Fixture + contract |
| RSS/Atom | Real | Fixture + malformed feed |
| Manual URL | Real JSON-LD extraction | Fixture + SSRF tests |
| Workable | Credentialed/best-effort; documented stub if endpoint changes | Fixture + config validation |
| Comeet | Credentialed; documented stub if token flow changes | Fixture + config validation |
| Adzuna | Credentialed; country coverage varies | Fixture + missing key |
| Jooble | Credentialed | Fixture + missing key |
| Careerjet | Credentialed | Fixture + missing key |
| Assisted | Real link builder + manual import | Unit + UI |
| Email alerts | Optional IMAP (P1) | Fixture/mock |

At least three adapters (Greenhouse, Lever, Ashby) work end-to-end against fixtures without network. RSS is a fourth. The live path is the same code with a real `HttpClient`. The remaining credentialed adapters are best-effort, fixture-tested paths, not a promise that every provider is live in every country.

## 6. Israel pack

`resources/packs/il.yaml` and seeded registry rows. Country `IL`; default cities: Tel Aviv-Yafo, Ramat Gan, Givatayim, Herzliya, Ra'anana, Kfar Saba, Netanya, Jerusalem, Haifa, Beer Sheva, Ashdod, Remote (Israel). Languages: Hebrew, English. Currency: ILS (₪), with USD/EUR for international remote roles.

**First-run truthfulness:** the pack is offered, not silently "working". Most Israeli boards are assisted; enabling them produces search links, not overnight job records. Onboarding therefore defaults to demo jobs + a prominent "Paste job link", and labels each source "opens a search" or "fetches jobs". Comeet/ATS company boards are the automated path for tech employers once the user adds a company token. This is the honest answer to "Israel-first" within the compliance posture.

| Source | Adapter | Mode | Compliance | Country | Notes / access decision |
|---|---|---|---|---|---|
| **AllJobs** | `assisted` | assisted | assisted | IL | Largest Israeli board. robots.txt allows many pages but disallows several search/API paths; no public jobs API. Scout opens a search and imports pasted URLs; optional email alerts via IMAP. |
| **Drushim** | `assisted` | assisted | assisted | IL | robots.txt disallows `/api/jobs/search*?*area=` and job API query patterns. Assisted only. |
| **JobMaster** | `assisted` | assisted | assisted | IL | robots.txt disallows `/api/`. Assisted only. |
| **JobNet** | `assisted` | assisted | assisted | IL | robots.txt disallows management and click-tracking paths; no public jobs API. Assisted only. |
| **GeekTime** | `rss` (disabled by default) | rss | allowed | IL | Has a public RSS feed, but it is a tech publication; only job-like items should be ingested, so it ships disabled with a note. |
| **Comeet career pages** | `comeet` | api | credentialed | IL/global | Public careers API requires a company UID/token; user adds companies. This is the preferred way to cover Israeli tech employers directly. |
| **Janglo** | `assisted` | assisted | assisted | IL | Community board; no stable public jobs API found. Assisted/manual. |
| **Nefesh B'Nefesh** | `assisted` | assisted | assisted | IL | Aliyah-focused board; no public API. Assisted. |
| **LinkedIn** | `assisted` | assisted | assisted | global | Never crawled or automated. Search link + paste. |
| **Indeed** | `assisted` | assisted | assisted | global | Never automated. Search link + paste. |
| **Facebook groups** | `manual` | manual | manual | IL | User copies a post/URL. No Meta API integration in v1. |
| **Telegram groups** | `manual` | manual | manual | IL | User copies a post/URL. No Telegram client in v1. |
| **Company career pages** | `manual`/`rss`/ATS | manual/rss/api | allowed | IL | Prefer the ATS API or JSON-LD page. |
| **VC portfolio boards** | `rss`/`manual`/ATS | rss/manual/api | allowed | IL | Grove, Team8, TLV Partners, Vertex, Viola, OurCrowd, etc.; add per fund if a public feed exists. |

### Search-link templates (assisted)

Templates are configurable per source and never executed by Scout:

```text
AllJobs:    https://www.alljobs.co.il/SearchResultsGuest.aspx?page=1&position={query}
Drushim:    https://www.drushim.co.il/jobs/search/{query_path}/
JobMaster:  https://www.jobmaster.co.il/jobs/?q={query}
JobNet:     https://www.jobnet.co.il/defaultEng.aspx?keyword={query}
LinkedIn:   https://www.linkedin.com/jobs/search/?keywords={query}&location={location}
Indeed:     https://www.indeed.com/jobs?q={query}&l={location}
Janglo:     https://www.janglo.net/index.php?option=com_community&view=search&q={query}
Nefesh:     https://www.nbn.org.il/community/jobs/?search={query}
```

The actual template is stored in source config (`search_url_template`) and validated: https, host must match the source host allowlist, `{query}`/`{location}` placeholders only.

### Israel-specific normalization

- Hebrew/English text: detect language by Unicode ratio; preserve Hebrew in quotes and documents.
- Cities: map "תל אביב", "Tel Aviv", "ת״א" to `Tel Aviv`; similarly Jerusalem/ירושלים, Haifa/חיפה, Beer Sheva/באר שבע.
- Remote: "היברידי" → hybrid, "מהבית" → remote, "משרד" → onsite.
- Salary: `₪`, `ש״ח`, `NIS`, "אלף" (thousand), monthly ("חודשי") vs annual ("שנתי"); range "45-60".
- Requirements: "חובה" (must), "יתרון" (advantage), "ניסיון" (experience), "היכרות" (familiarity), "שנים" (years).
- Work authorization: "אזרחות ישראלית" / "אישור עבודה" / "ספונסרשיפ" signals.
- Language: "עברית ברמה גבוהה", "אנגלית שפת אם".

## 7. Country pack file format

```yaml
# resources/packs/il.yaml
id: il
name: Israel
version: 1
countries: [IL]
default_country: IL
cities:
  - name: Tel Aviv
    aliases: [Tel Aviv-Yafo, תל אביב, תל אביב-יפו, ת״א]
    country: IL
languages: [he, en]
currency: ILS
salary_periods: [month, year]
sources:
  - slug: alljobs
    name: AllJobs
    adapter: assisted
    mode: assisted
    compliance: assisted
    country_codes: [IL]
    config:
      search_url_template: "https://www.alljobs.co.il/SearchResultsGuest.aspx?page=1&position={query}"
    notes: "Assisted search only; no crawling."
  # ...
notes:
  - "Hebrew and English are both common; do not assume English-only roles."
  - "Work authorization is a hard constraint for many candidates."
```

`application/sources.py` loads packs from the package resources and upserts registry rows by slug on `init` and `upgrade` **only if the user has not edited them** (`user_modified=0`). User edits are preserved.

Pack validation: unique slugs, valid adapter, mode/compliance consistency, valid ISO country codes, HTTPS URLs, no credential values in YAML (only `credential_ref` names).

## 8. Adding a country

1. Create `resources/packs/<id>.yaml` with cities, languages, currency, and source entries.
2. Prefer existing adapters (assisted/manual are always available; ATS feeds need company tokens).
3. If a new site has an official API or feed, add an adapter with fixtures and a contract test.
4. Add normalization aliases (cities, remote terms, salary formats) to the pack.
5. Add tests for pack loading, link templates, and at least one fixture job.
6. Add docs to `docs/sources.md` and a compliance note.

No country-specific conditional in application code. The matching engine reads the pack's cities/languages/currency; the source registry reads the pack's entries.

## 9. Dedupe design

Two levels:

1. **Exact canonical key**: `sha256(normalized_company | normalized_title | normalized_location)`. Same listing from two sources merges.
2. **Fuzzy candidate**: token set ratio on title/company + same city, plus salary/location proximity. Conservative threshold (≥0.92) and only when company and city both match. A merge is recorded with both origins; the canonical URL prefers the employer/ATS URL over an aggregator. If uncertain, keep separate and show a "possible duplicate" badge (P1).

When a merge happens, `job_aliases` stores the old canonical key → canonical job. Future inserts that normalize to the old key resolve to the canonical job instead of creating a third row. Deleting a source removes its origins but never deletes the job; a job with no live origins becomes `stale`, not orphaned.

Normalization for keys: lowercase, Unicode NFKC, strip punctuation/legal suffixes (`Ltd`, `בע"מ`), collapse whitespace, map remote synonyms. Company names are normalized separately from display names.

Cross-source ordering: employer ATS (api) > company RSS > credentialed aggregator > manual/assisted. The canonical job keeps the ATS `apply_url` when available.

## 10. Source health

States and transitions:

- `ok` → `degraded` after 1 failure; `degraded` → `ok` on success; 3 consecutive failures → `needs_attention` (same `degraded` with a stronger label); credential error → `needs_credential`; robots disallow → `blocked`; user disabled → `disabled`; assisted → `assisted` (not a failure).
- Health stores `last_error_category` (auth, network, parse, robots, rate_limit, config) and a user-facing hint; no stack traces.
- A source with no successful run in 24h (API/RSS, enabled) appears in Today's "needs attention" section.
- Source runs never delete jobs; stale marking is a separate successful full-scan decision.

## 11. Legal and ethical constraints (source layer)

- No mass scraping; no crawler for boards that disallow it.
- No fake accounts, no credential sharing, no CAPTCHA bypass, no anti-bot evasion.
- No automated LinkedIn/Indeed access; assisted links only.
- Respect robots.txt and published terms; if a source's terms are unclear, default to assisted.
- Privacy: only public job data; no candidate/recruiter personal data harvesting; no LinkedIn profile scraping.
- Rate limits are conservative; Scout is a personal tool, not an aggregator.
- Credentials are per-source, encrypted, and never exported/logged.
- The user can disable any source; deletion removes its origins and stale jobs are handled safely.

## 12. Tests for the source layer

- Adapter contract: `fetch` returns valid `RawJob`s for each fixture; no network; deterministic.
- Config validation: missing board token, wrong mode, assisted source scheduled, HTTP URL, unknown country.
- Robots: allow, disallow, missing robots, crawl-delay, cache, fetch failure (fail closed for HTML; explicit policy for APIs).
- Rate limit/retry: 429 with `Retry-After`, 5xx retry, 4xx no retry.
- Normalization: IL/global fixtures; Hebrew; salary formats; remote/hybrid; seniority; language; visa.
- Dedupe: exact across sources; fuzzy near-duplicate; no false merge of different cities/companies.
- Assisted: template validation, host allowlist, URL encoding, no fetch.
- Manual import: JSON-LD valid/missing, private IP rejection, redirect to private IP, size limit, non-HTML.
- Credentials: missing key error is actionable; secret never in run error or logs.
- Pack loading: IL/global, idempotent upsert, user edits preserved.
- Source health transitions and Today surfacing.
