# 10 — Matching and tailoring design

**Status:** planning baseline
**Core stance:** matching and document assembly are deterministic, inspectable, and testable. A model may improve prose, but it cannot improve the facts.

## 1. Why not an opaque score

A single "87% match" is easy to sell and hard to trust. It hides:

- which requirements were considered;
- whether a missing must-have was noticed;
- whether salary/location/authorization were checked;
- whether the CV actually contains evidence or just keywords;
- whether the model invented a reason.

Scout's score is a **sum of visible components**, each backed by evidence rows. The UI can always answer: *which posting line, which fact, how many points, and why?*

## 2. Matching pipeline

```text
job description ──> requirement extraction ──> requirement rows
                                                    │
profile facts ──> fact corpus + aliases ────────────┤
                                                    ▼
preferences/constraints ───────────────────> hard constraint checks
                                                    │
                                                    ▼
                                       weighted component scoring
                                                    │
                                     ┌──────────────┴──────────────┐
                                     ▼                             ▼
                              evidence rows                  summary text
                          (support/gap/risk)             (deterministic prose)
```

The pipeline is pure: `match(job, requirements, facts, profile, preferences, constraints, feedback) -> MatchResult`. It receives no DB connection and makes no network call.

## 3. Requirement extraction

### 3.1 Segmentation

1. Convert HTML to text, preserving headings, bullets, and blank lines.
2. Split into sections by headings (responsibilities, requirements, qualifications, benefits, about, etc.; Hebrew equivalents).
3. Split each section into bullets and sentences. Keep the exact quote and character offset.
4. Skip boilerplate: equal-opportunity statements, legal notices, benefits-only lines, "apply now", social links.
5. Keep at most 80 candidate lines; cap for performance and UI clarity.

### 3.2 Classification

| Signal | Classification | Examples |
|---|---|---|
| must/required/minimum/need + skill | `must_have` | "5+ years of Python", "חובה ניסיון ב-SQL" |
| preferred/plus/advantage/nice to have + skill | `nice_to_have` | "Kubernetes is a plus", "יתרון: Erfahrung mit AWS" |
| responsibility verbs | `responsibility` | "Design and operate event-driven services" |
| salary/location/remote/language/visa/authorization | `signal` | "Hybrid, 3 days in Tel Aviv", "Must be authorized to work in Israel" |
| everything else with a known skill | `nice_to_have` (low weight) | "You will work with PostgreSQL" |
| no known skill | `responsibility` (low weight) or ignored | "Collaborate with product" |

Hebrew cues: `חובה` (must), `נדרש/נדרשת` (required), `יתרון` (advantage), `ניסיון` (experience), `היכרות` (familiarity), `שנים` (years), `שפת אם` (native), `רמה גבוהה` (high level).

### 3.3 Skill lexicon

A skill is a canonical key with aliases:

```json
{
  "python": ["python", "py", "python3"],
  "postgresql": ["postgresql", "postgres", "psql"],
  "kubernetes": ["kubernetes", "k8s", "eks", "gke"],
  "typescript": ["typescript", "ts"],
  "react": ["react", "react.js", "reactjs"],
  "hebrew": ["hebrew", "עברית"],
  "english": ["english", "אנגלית"],
  "distributed-systems": ["distributed systems", "event-driven", "streaming"]
}
```

The lexicon has two layers:

1. **Profile-derived aliases**: every skill fact contributes its title and tags. If a user lists "BigQuery", that becomes a skill key.
2. **Built-in lexicon**: common engineering/product/data/design skills, tools, languages, and soft skills. Kept in `domain/matching/lexicon.py` with tests. No giant ontology; unknown skills still work through exact profile aliases.

Matching is token-aware, not substring-blind: `go` does not match "good"; `r` does not match every word; word boundaries and normalized tokens are used. Multi-word aliases are matched as phrases.

### 3.4 Evidence selection

For each requirement with a skill:

- Search facts (verified first, then unverified) for the skill alias in title, detail, tags, metric, scope.
- Prefer a fact in a relevant experience (recent, same domain), then the most specific quote.
- Build `fact_quote` from the sentence/bullet containing the alias, capped at 400 chars.
- Explanation: "Profile fact F-12 explicitly mentions Python in a backend role."
- If no fact: `polarity=gap`, explanation names the requirement and says no profile fact was found. This is not an accusation; it is a prompt to add evidence.

For responsibility lines without a skill, no gap is created; they are context, not requirements.

### 3.5 Hard constraints

| Constraint | Behaviour |
|---|---|
| Location: onsite/hybrid and city not in preferred locations, relocation=none | `blocked` with a location reason; override possible per job with audit |
| Country outside work authorization and visa sponsorship != "yes" | `blocked` with authorization reason; unknown sponsorship becomes a risk, not a block |
| `needs_visa_countries` contains job country and sponsorship != "yes" | `blocked` |
| Industry in `industries_avoid` (known company industry) | `blocked` |
| Unpaid/commission-only and user has a salary floor | `blocked` |
| Relocation required and relocation=none | `blocked` |
| Salary below floor | risk + deduction, not block (user can override preference) |
| Language requirement above profile level | gap + deduction, not block (unless language is "native only" and user is below) |
| Unknown location/salary/visa | neutral/risk, never a false block |

Overrides are stored on the match or job state (`override_reason`, actor, time), not by mutating global preferences. The UI shows "Blocked — overridden for this job".

## 4. Scoring

### 4.1 Components

| Component | Weight | Awarded |
|---|---|---|
| Skills / requirements | 35 | `35 * supported_weight / total_weight`; if no requirements, 21 (neutral) |
| Experience / seniority | 20 | 20 meets; 14 one level below or ≤1 year short; 8 two levels; 4 otherwise; 12 unknown |
| Role / title fit | 10 | 10 exact/alias; 7 adjacent; 3 weak; 0 unrelated; 6 unknown |
| Location / remote | 15 | 15 match; 10 same country/commutable; 5 remote but preference mismatch; 0 hard mismatch (usually blocked) |
| Salary | 10 | 10 at/above floor; 6 unknown; 2 within 15% below; 0 further below |
| Language | 5 | 5 meets; 2 partial/unknown; 0 missing |
| Authorization | 5 | 5 authorized; 2 unknown; 0 needs sponsorship (blocked if explicit) |

Weights sum to 100. Awarded values are rounded to integers after summation, with a deterministic rounding rule (largest remainder) so the displayed components always sum to the total.

**Two numbers:** `potential` is the score before must-have gating; `ready` is the ranked score after gating. The UI always shows both when they differ. Jobs sort by `ready` first, then `potential`. A false must-have is correctable per job (audited) without changing global rules.

### 4.2 Must-have gate

- If any **assessable must-have skill** has no supporting fact, `must_have_pass=false`.
- The total is capped at 49 (the top of `stretch`).
- The summary starts with "One must-have gap: ..." or "Must-have gaps: ...".
- A must-have requirement without a known skill is not counted as assessable; it becomes a responsibility/context line. This avoids pretending Scout understood every sentence.
- If a hard constraint blocks, score may still be computed for transparency but `verdict=blocked`, and Today excludes it by default.

### 4.3 Verdicts

| Verdict | Score | Meaning |
|---|---|---|
| `strong` | 80–100 and must-have pass | Worth serious effort now |
| `good` | 65–79 and must-have pass | Worth a look; some gaps |
| `stretch` | 45–64 or must-have gap | Possible, but the gap is real |
| `poor` | <45 | Not a good use of time |
| `blocked` | any | A hard constraint is violated |

### 4.4 Worked example

Job: Senior Backend Engineer, Acme, Tel Aviv, hybrid, ₪45–60k/month.
Profile: 6 years Python/PostgreSQL, distributed systems, no Kubernetes; authorized in IL; Hebrew fluent, English professional; minimum ₪40k.

| Component | Calculation | Awarded |
|---|---|---|
| Skills | 8 supported weight of 10 total (Kubernetes missing, must) | 28/35 |
| Experience | Senior + 6 years meets | 20/20 |
| Role | "Backend Engineer" exact | 10/10 |
| Location | Tel Aviv hybrid matches | 15/15 |
| Salary | Range above floor | 10/10 |
| Language | Hebrew/English meet | 5/5 |
| Authorization | IL authorized | 5/5 |
| **Total** | | **93 → capped 49 (must-have gap) → stretch** |

This is deliberate: a missing must-have is not hidden by strong other components. The UI shows 49 `stretch`, with a note "Would be 93 without the Kubernetes gap." The "would be" is shown only as a diagnostic, never as the ranking score.

### 4.5 Summary generation

Deterministic template:

- 2 strongest support skills: "Strong match on Python, PostgreSQL and distributed systems."
- 1 must-have gap: "One must-have gap: production Kubernetes ownership."
- up to 2 risks: "Risks: on-call rotation; salary band not stated."
- optional positive constraint: "Hybrid in Tel Aviv fits your commute."
- blocked: "Blocked: role requires 5 days/week on-site in Jerusalem; your constraints allow hybrid in Tel Aviv."

No model is required. If a model is used to polish the summary, it must not add claims; the UI labels it "edited summary" and keeps the deterministic version.

## 5. User feedback

- Thumbs up/down with reasons: role, seniority, location, salary, company, stack, other.
- Stored in `match_feedback`; used to adjust component weights within ±25% (normalized back to 100), never to change evidence.
- A downvote on "stack" reduces the skills weight; it does not change the facts or hide the gap.
- Feedback is visible per job and in a small "what Scout learned" note on Today (e.g., "You marked 3 roles as location mismatches; location weight adjusted").
- Bounded and reversible (reset learning in Settings).
- No feedback-based hiding of must-have gaps.

## 6. Tailoring pipeline

```text
job + requirements + match + base CV + facts + options
        │
        ▼
  select relevant facts (deterministic)
        │
        ▼
  compose CV / letter (deterministic templates)
        │
        ├── optional LLM rewrite of selected bullets (validated)
        ▼
  build claim ledger (text → fact IDs + quotes)
        │
        ▼
  validate claims (numbers, entities, dates, fact existence)
        │
        ├── fail → keep deterministic draft / mark rejected claims
        ▼
  diff vs base + change summary
        │
        ▼
  draft document + version + warnings
```

### 6.1 Fact selection

Score each fact:

- +3 for each job skill alias in title/detail/tags;
- +2 for each target-role token in title;
- +1 for recency (end date within 5 years);
- +1 if verified;
- +1 if it has a metric or scope;
- -2 if archived;
- -1 if it duplicates another selected bullet (token-set similarity > 0.85).

Selection rules:

- Include all current/previous experiences (max 4, most recent first); older roles can be collapsed.
- For each experience, include up to 3 achievements, prioritized by score; never invent a bullet.
- If an experience has no selected achievements, show the role with its scope/detail (if any), not a fabricated bullet.
- Skills: only profile skills; order by job frequency then proficiency; never add a skill not in the profile.
- Summary: 2–3 sentences, only facts + target role.
- Cover letter: 3–4 paragraphs, 180–280 words default; one paragraph connects to the company using a quote from the posting (not invented research).
- Projects/education/languages included when relevant or required.

### 6.2 Deterministic CV structure

```markdown
# {full_name}
{headline} · {location} · {email} · {phone}
{links}

## Summary
{2–3 sentences assembled from profile + matched facts}

## Experience
### {title} · {organization} · {start}–{end} · {location}
- {achievement detail} ({metric/scope if not already in detail})
- ...

## Skills
{grouped skill list}

## Projects
### {name} · {role} · {url}
{description}

## Education
### {institution} · {degree} · {dates}

## Languages
{name — level}
```

Rules: no new adjectives that imply unverified scale; numbers only from facts; dates from facts; employer/title exactly as stored; contact details from profile; missing sections omitted. The renderer escapes HTML.

### 6.3 Cover letter structure

```text
Dear {hiring team / name if known},

I am applying for {role} at {company}. {1 sentence connecting the role's
must-have to a real fact, with fact link.}

{1 paragraph: 2 achievements with metrics, linked to facts, relevant to the
posting's top requirements.}

{1 paragraph: why this company/role, using a quote or stated focus from the
posting; no invented funding/culture claims.}

I would welcome the chance to discuss how my experience with {skills} can
help {company}. {Closing}.

{Name}
```

Tone options: `direct`, `warm`, `formal`; length `short` (120–160 words), `standard` (180–240), `detailed` (240–300). The deterministic composer supports direct/standard; warm/formal are model-only stylistic variants that cannot change facts.

### 6.4 Claim ledger and validation

Each narrative line is a claim:

```json
{
  "section": "experience.acme.1",
  "text": "Built an event-driven ingestion pipeline handling 40M events/day",
  "fact_ids": ["fact_01J..."],
  "validation": "grounded"
}
```

Validation rules:

1. **Existence**: every fact ID exists, belongs to the profile, is not archived.
2. **Coverage**: the claim has at least one fact; skills claims link to skill facts; summary claims link to the facts used.
3. **Numbers**: every numeric token (years, %, money, team size, volume, dates) must appear in a linked fact's detail/metric/scope/quote (allowing formatting normalization: `40M` ↔ `40,000,000`, `6 years` ↔ dates spanning 6 years only if the fact states years).
4. **Entities**: organizations, titles, products, and locations in the claim must appear in a linked fact or the job/profile identity. A new proper noun is rejected. Hebrew has no capitalization; use exact fact containment and mark uncertain cases `needs_review`.
5. **Dates**: date ranges must match linked experience facts.
6. **No negation flip**: the validator checks that key terms are not negated relative to the fact (e.g., fact says "not responsible for", claim says "led"). A model rewrite that changes agency/ownership is rejected.
7. **No missing result**: a STAR result or achievement without a recorded result is labelled "result not recorded"; the composer does not invent one.
8. **Content binding**: each generated document stores `content_sha256`; an approval payload includes it. Editing after approval-request is blocked because the document is frozen; execution re-hashes content and fails on mismatch.
9. **Normalization tolerance**: employer variants ("Acme" vs "Acme Ltd"), skill aliases ("Postgres" vs "PostgreSQL"), and derived years ("6+ years" from dated roles) are normalized before comparison. Derived years are allowed only when dates span that duration and the linked facts are sufficient; otherwise `needs_review`.

A claim that fails is `rejected`; a claim that is plausible but needs a human decision is `needs_review` (e.g., a wording change that removes a metric). Approval requires all claims to be `grounded`, or `needs_review` explicitly confirmed by the user with a note in `document_claim_confirmations`. Rejected claims block approval.

### 6.5 Optional model editing

- Provider `rules` by default; no network call.
- `openai-compatible` adapter: user-configured base URL/model/key; OpenAI chat completions format.
- Prompt: system instructions + a JSON schema: `{"bullets":[{"fact_id":"...","text":"..."}]}`. The model may only rewrite bullets for which it was given a fact; it must not add bullets.
- Temperature 0.2; max output tokens from settings; 60 s timeout.
- The response is validated before use. Any hallucinated fact ID, new number, new entity, or missing fact → reject the model output and keep the deterministic draft. The failure is recorded in `model_calls` and shown as a warning.
- The prompt version and hash are stored; the prompt text is not stored (privacy).
- The model can be disabled per document; the UI labels `model: rules` or `model: provider/model`.
- No model is allowed to write company research, salary claims, authorization claims, or interview answers without source validation.

### 6.6 Diff and change summary

- `difflib.unified_diff` over normalized lines (strip trailing spaces, keep bullets).
- Stats: added/removed/unchanged lines, changed sections.
- A human-readable summary is derived from line diffs: "Summary rewritten; 2 bullets reordered; skills reordered; no new facts."
- The base CV is never mutated. The tailored document stores `base_cv_id` and a content hash.
- The diff is shown before approval; approval payload includes the document version, content hash, and diff hash.

### 6.7 Versions and immutability

- Draft v1 → edit (if no approval) → v1 updated, or v2 if an approval/export exists.
- `approved` and `exported` versions are immutable; "edit" creates a new draft version with `previous_id`.
- Export writes a file per version; re-export creates a new file and record.
- Application documents reference the exact version and hash.

## 7. Evaluation and golden tests

- **Matching goldens**: 12 job/profile pairs with expected support/gap sets and score bands (not brittle exact scores unless inputs fixed). Snapshot components and evidence.
- **Requirement extraction**: English/Hebrew fixtures, must vs nice, salary/location/visa/language.
- **False-positive tests**: "Go" vs "good", "React" vs "reaction", "R" vs words, Hebrew token boundaries.
- **Tailoring goldens**: deterministic CV/letter for a fixture profile with expected claims and no invented numbers.
- **Validator attacks**: fabricated metric, new employer, changed title, date mismatch, negation, unsupported skill, model injection.
- **Property tests**: a composed document never contains a numeric token absent from its linked facts; every bullet claim has ≥1 fact; score components sum to total.
- **Regression corpus**: 20 real-world-style postings (anonymized) with expected extraction behavior; no network.

## 8. Deliberate limitations

- No semantic embeddings in the core score. Token/alias matching is explainable and cheap; embeddings can be an optional dedupe/research aid later, not a source of truth.
- No claim of ATS compatibility or hiring probability.
- No automatic translation of a CV; the user can add language variants as facts/documents.
- No salary conversion without an explicit rate; cross-currency comparisons are marked unknown.
- No inference of protected characteristics, age, gender, nationality, or health.
- No scraping of company culture/reviews; company research is sourced notes.
