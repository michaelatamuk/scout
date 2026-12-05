# 03 — Competitor study

**Status:** planning baseline; desk research 2026-12-05
**Method:** vendor pricing/help pages and independent reviews where vendor pages were incomplete. Prices are indicative, quoted in USD unless stated, and change often. This is a product study, not legal advice.

## 1. Executive read

The market is crowded at the edges and thin in the middle.

- **Job boards** are strong at inventory and weak at candidate-side decision support. Their incentive is recruiter revenue, sponsored placement, and applications.
- **Resume tools** are strong at formatting and keyword scoring, weak at truth, tracking, and follow-through.
- **Trackers** are strong at recording, weak at discovery and document provenance. Several already combine tracker + tailoring + letters, so "all-in-one" alone is not a differentiator.
- **Auto-appliers** optimise volume, create quality and legal risk, and leave the candidate with weak evidence of what was actually sent.
- **Interview tools** are increasingly live-assistance products, a different category with different ethics and pricing.
- **Horizontal assistants** (ChatGPT, Claude, Copilot) can do individual steps but do not own state, sources, approvals, or an auditable workflow.

Scout's differentiation is not "AI" and not merely bundling. It is the **connected workflow with two-sided evidence and explicit approval**, local-first and country-aware, aimed at people who make a small number of careful applications. The switching case is strongest for technical, privacy-minded candidates who distrust hosted CV tools. The plan does not claim that no other product combines tracking and tailoring; it claims that no surveyed product combines this specific evidence/approval/source-registry posture.

## 2. Landscape

### 2.1 Job search and matching

| Product | What it does well | Pricing / access (checked Dec 2026) | Trust / legal posture | Gap Scout exploits |
|---|---|---|---|---|
| **LinkedIn Jobs** | Largest professional graph, alerts, Easy Apply, recruiter visibility, salary filters | Free for candidates; premium tiers and recruiter products | User agreement prohibits bots, scraping, and third-party automation; account restrictions enforced. Not a crawler target. | No candidate-side evidence model; no tailoring workflow; Easy Apply encourages low-effort volume. Scout uses LinkedIn as a user-assisted source only. |
| **Indeed** | Massive inventory, alerts, salary data, employer tools | Free for candidates; sponsored postings | Terms prohibit automating Indeed Apply outside official vendors | No document provenance or approval trail; aggregation duplicates. Assisted/manual only in Scout. |
| **Glassdoor** | Company reviews, salary data, interview reports | Free; employer products | Scraping restrictions; user-generated content quality varies | Research is useful but disconnected from the application. Scout stores research notes with sources. |
| **Welcome to the Jungle (formerly Otta)** | Curated tech/startup roles, company profiles, salary transparency, preference-based matching | Free for candidates; employers pay | Account required for personalised search; no auto-apply | Closed matching, limited geography, "why this match" was still an upcoming feature in 2026 help docs. Scout is open, local, and explainable. |
| **Wellfound (formerly AngelList Talent)** | Startup roles, salary/equity transparency, one profile, direct founder contact | Free for candidates; employers pay for promotion/sourcing | Platform terms apply; profile visibility | Startup-only, no evidence-linked CV tailoring or approval workflow. Scout can ingest public ATS/company sources including startups. |
| **ZipRecruiter** | Broad inventory, alerts, employer reach | Free for candidates; paid employer plans | Aggregator; terms restrict scraping | Volume-oriented, weak fit explanations. |
| **AllJobs (IL)** | Largest Israeli board; Hebrew coverage; CV tools; alerts | Free search; optional VIP subscription (~₪59/month as displayed in 2026) | robots.txt allows much of the site but disallows several search/API paths; no public jobs API found | Strong inventory, weak candidate-side workflow. Scout uses assisted search links/email alerts, not crawling. |
| **Drushim (IL)** | Large Hebrew board with strong hi-tech section; free search | Free for candidates | robots.txt allows general pages but disallows API search query patterns | Same: discovery is not the bottleneck; decision support is. |
| **JobMaster (IL)** | Hebrew board strong in industry, logistics, admin, sales, service; dated listings | Free for candidates | robots.txt allows pages, disallows `/api/` | Scout's Israel pack includes assisted access, not scraping. |
| **JobNet (IL)** | Free Hebrew general board | Free | robots.txt disallows management/click-tracking paths | Assisted source. |
| **GeekTime (IL)** | Tech media and job content | Free | robots allows search restrictions; RSS feed available | Could be an RSS/news source, not a job inventory. |
| **Comeet (IL/global)** | ATS used by many Israeli companies; hosted career pages | Employer-paid ATS | Public careers API requires company token/UID; pages are public | Scout supports Comeet-style company boards as a first-class ATS adapter, with per-company config. |
| **Janglo (IL)** | Community board, English-friendly, local services and jobs | Free | robots.txt mostly open; no stable jobs API | Assisted/RSS where a feed exists; manual otherwise. |
| **Nefesh B'Nefesh** | Aliyah-focused jobs and resources, English-friendly | Free | Site terms apply; no public API | Assisted source; Scout's language/authorization checks are more useful than another listing feed. |

### 2.2 AI career tools

| Product | What it does well | Pricing / access (checked Dec 2026) | Trust model | Gap Scout exploits |
|---|---|---|---|---|
| **Teal** | Free tracker and resume builder, keyword matching, Chrome clipper, AI bullets/letters | Free forever; Teal+ $13/week, $29/30 days, $79/90 days | Hosted SaaS; user reviews documents; no auto-submit | Keyword-centric, not evidence-linked; no source registry; no approval/audit model. |
| **Huntr** | Kanban tracker, Chrome clipper, resume tailoring, cover letters, contacts | Free up to 100 jobs, 2 tailored resumes; Pro $40/month, $90/quarter, $160/6 months | Hosted SaaS; autofill, no auto-submit on free | Strong tracker, weaker discovery and evidence. Scout owns the full loop and stores documents locally. |
| **Jobscan** | ATS/keyword match score, resume optimization, tracker, auto-apply credits | Free 5 scans/month; Premium $49.95/month or $89.95/quarter | Hosted SaaS; score is vendor-specific, not an employer ATS score | Opaque score and keyword gaming; Scout shows two-sided evidence and refuses unsupported claims. |
| **Rezi** | Resume builder, ATS-focused templates, AI writing | Free builder; Pro subscription (varies by term) | Hosted SaaS | Document-first, not workflow-first. |
| **Careerflow** | LinkedIn optimizer, tracker, autofill, AI resumes, mock interviews | Free limited; Premium $23.99/month ($8.99/week, $172.99/year); Premium Plus $44.99/month | Hosted SaaS; autofill, premium interview tools | Bundled tools, but no evidence/approval model or local data ownership. |
| **Simplify** | Free autofill Copilot, tracker, Gmail integration; paid AI and Autopilot | Free; Simplify+ $19.99/week, $39.99/month, $89.99/3 months; Autopilot credits | Hosted SaaS; Copilot is review-first, Autopilot submits automatically | Autopilot is the opposite of Scout's posture. Scout has no silent submission and no credit-metered volume. |
| **Sonara** | Auto-apply service, job matching, application queue | No public price page; reported trial then subscription; relaunched under BOLD in 2024 after original shutdown | Hosted, auto-submit, US-focused | Demonstrates demand and the risk: opaque applications, weak matching, account/data continuity concerns. Scout is inspectable and local. |
| **AIHawk (open source)** | Browser automation for LinkedIn Easy Apply; large community | Free code; user supplies LLM/API and browser stack | AGPL; archived canonical repo in 2026; LinkedIn features removed after platform pressure; account-ban risk | Proves demand for automation, not a trustworthy product architecture. Scout deliberately does not automate LinkedIn. |
| **JobCopilot / LazyApply / similar** | High-volume auto-apply across boards | Subscription / credits | Hosted, automation-heavy, platform-risk | Volume is not the job. Scout optimises for fit and evidence. |

### 2.3 Interview preparation

| Product | What it does well | Pricing / access (checked Dec 2026) | Trust / ethics | Gap Scout exploits |
|---|---|---|---|---|
| **Final Round AI** | Live interview copilot, practice, debriefs, coding screen help | Free prep only; Pro from ~$25/month billed yearly; monthly/quarterly plans reported at $83–$150/month depending on term | Live covert assistance; records sessions; no free live trial | Scout prepares before the interview from the user's real evidence; no live impersonation or covert assistance. |
| **Google Interview Warmup** | Free spoken practice, transcript, ungraded insights | Retired in 2025–2026; old URLs redirect | Was private and free | The market lost a free, ungraded practice loop. Scout can offer a local, text-based mock with no score theatre. |
| **Interviewer.AI** | AI video interviews for employers, interview analytics | Employer SaaS, 14-day trial, custom/enterprise | Hiring-side tool, not candidate-side | Different buyer. Scout is candidate-side. |
| **Yoodli / Big Interview / Prept / Huru** | Practice, feedback, structured questions | Mixed free/paid tiers | Hosted; some record audio/video | Scout grounds questions and STAR stories in the user's facts and the actual posting, and keeps data local. |

### 2.4 Horizontal agents

| Product | What it does well | Why it is not Scout |
|---|---|---|
| **ChatGPT** | General reasoning, writing, browsing, memory, custom GPTs | No durable job/application schema, no source registry, no approval ledger, no local ownership. Every session starts from context the user reconstructs. |
| **Claude / Claude Code** | Strong long-context writing and tool use; can drive files/CLI | A general tool, not a product with job states, evidence links, approvals, and a daily operating loop. |
| **Microsoft Copilot** | Office integration, enterprise distribution | Employer/Microsoft ecosystem; not candidate-side workflow. |
| **openJiuwen / agent frameworks** | Agent runtime, orchestration, tools | Frameworks, not a career product. Scout deliberately is not a general agent framework. |

## 3. Feature comparison

Legend: ● first-class, ◐ partial, ○ absent/weak.

| Capability | LinkedIn | Indeed | WTTJ/Otta | Teal | Huntr | Jobscan | Simplify | Sonara | Final Round | Scout |
|---|---|---|---|---|---|---|---|---|---|---|
| Broad job inventory | ● | ● | ◐ | ○ | ○ | ◐ | ◐ | ◐ | ○ | ◐ (configurable sources) |
| Country packs / source registry | ○ | ○ | ◐ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| Dedupe across sources | ○ | ◐ | ◐ | ○ | ○ | ○ | ◐ | ◐ | ○ | ● |
| Explainable fit with posting quotes | ○ | ○ | ◐ | ◐ | ◐ | ◐ (keyword) | ◐ | ○ | ○ | ● |
| Evidence from CV facts | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| Tailored CV | ○ | ○ | ○ | ● | ● | ● | ● | ● | ○ | ● |
| Fact-grounded claims + validation | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| Cover letter | ○ | ○ | ○ | ● | ● | ● | ● | ● | ○ | ● |
| Diff/version history | ○ | ○ | ○ | ◐ | ◐ | ◐ | ◐ | ○ | ○ | ● |
| Application tracker | ◐ | ◐ | ◐ | ● | ● | ● | ● | ◐ | ○ | ● |
| Document version sent | ○ | ○ | ○ | ◐ | ◐ | ○ | ◐ | ○ | ○ | ● |
| Approval before outbound | n/a | n/a | n/a | n/a | n/a | ○ (credits) | ○ (Autopilot) | ○ | n/a | ● |
| Follow-ups / deadlines | ○ | ○ | ○ | ● | ● | ● | ● | ◐ | ○ | ● |
| Email reply association | ○ | ○ | ○ | ○ | ● (Gmail) | ○ | ● (Gmail) | ○ | ○ | ◐ (optional IMAP) |
| Interview prep from role + facts | ○ | ○ | ○ | ◐ | ◐ | ◐ | ◐ | ○ | ● | ● |
| Local-first / self-hosted | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| No telemetry | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ● |
| Export everything | ◐ | ◐ | ◐ | ◐ | ◐ | ○ | ◐ | ○ | ○ | ● |
| User-assisted LinkedIn/Indeed | n/a | n/a | n/a | ◐ | ◐ | ◐ | ◐ | ◐ | n/a | ● (by design) |

## 4. Pricing observations

The market has converged on subscription bundles and time-boxed job-search pricing:

- resume/tracker tools cluster at **$24–$50/month** (Careerflow $23.99, Teal $29/30 days, Huntr $40, Jobscan $49.95, Simplify $39.99);
- weekly pricing is common and expensive over a long search (Teal $13/week, Simplify $19.99/week);
- auto-apply is sold as credits or a premium tier (Jobscan Auto Apply credits, Simplify Autopilot);
- interview copilots are the most expensive per month (Final Round's monthly tiers reported at $83–$150 depending on term);
- boards are free to candidates and monetise employers, which shapes their recommendations.

Scout is **free and MIT-licensed**. Its cost is the user's time, optional model usage, and optional hosting. That is a different value proposition: ownership and control rather than a subscription to a closed workflow.

## 5. Trust and legal posture comparison

| Approach | Examples | Risk | Scout's stance |
|---|---|---|---|
| Official APIs | Greenhouse, Lever, Ashby, Adzuna, Jooble, Careerjet | Low; credentials/terms apply | Preferred for automated sources. |
| Public career pages / JSON-LD | Company ATS pages | Low–medium; robots and rate limits apply | Allowed where permitted; fetch politely, cache, identify. |
| RSS/email alerts | Company feeds, newsletters, job alerts | Low | Preferred for boards without APIs. |
| Assisted links | LinkedIn, Indeed, AllJobs, Drushim, JobMaster, JobNet, Janglo, Nefesh B'Nefesh | Low; the user browses | Default for restricted boards. Scout builds search links and imports pasted URLs. |
| HTML scraping at scale | Job board crawlers, aggregators | Medium–high; ToS, robots, anti-bot, legal exposure | Not supported. No CAPTCHA bypass, no fake accounts, no proxy rotation. |
| Browser automation inside a logged-in board | AIHawk-style LinkedIn Easy Apply | High; account restriction, ToS breach, quality risk | Not supported. No auto-apply inside LinkedIn/Indeed. |
| ATS form submission | Auto-appliers | Medium; terms and accuracy risk | Human opens/submits. Scout can prepare and record; approval required. |

## 6. What competitors teach Scout

1. **Teal/Huntr prove the tracker is sticky**, but tracking without discovery or evidence is bookkeeping.
2. **Jobscan proves users want a score**, but a single opaque number invites gaming. Scout must show the arithmetic and the quotes.
3. **Simplify proves autofill is valuable**, but Autopilot is a trust boundary Scout should not cross.
4. **Sonara proves demand for "do it for me"**, and its history proves the risk of opaque, hosted application queues.
5. **AIHawk proves demand for automation**, and LinkedIn's response proves the legal/account risk.
6. **WTTJ/Otta proves curation and company context matter**, but closed matching and limited geography leave room for a local, country-aware system.
7. **Final Round proves interview willingness-to-pay**, but covert live help is a different ethical product. Scout's opportunity is preparation grounded in the candidate's own evidence.
8. **Google Interview Warmup's retirement** leaves a gap for a free, private, ungraded practice loop.

## 7. Scout's positioning statement

> For technical, privacy-minded candidates who make a small number of careful applications, Scout is a private career agent that runs the job search as an evidence-backed workflow. Unlike job boards, resume scanners, trackers, or auto-appliers, Scout connects discovery, explainable matching, fact-grounded tailoring, explicit approval, application tracking, and interview preparation in one local system that shows its work and never sends anything without you. If you want maximum volume or a fully hosted autofill service, Scout is not for you.

## 8. Sources consulted

Vendor and review pages, read December 2026:

- Teal pricing and Teal vs Teal+ help: <https://www.tealhq.com/pricing>, <https://help.tealhq.com/en/articles/9530153-teal-vs-teal>
- Huntr pricing and help: <https://huntr.co/pricing>, <https://help.huntr.co/en/articles/10714568-plan-types-and-pricing>
- Jobscan pricing: <https://jobscan.co/pricing>
- Simplify pricing/help: <https://help.simplify.jobs/articles/5623502-whats-included-in-simplify-features-and-pricing>
- Careerflow pricing: <https://www.careerflow.ai/>
- Sonara status reporting: <https://apiva.ai/blog/what-happened-to-sonara>, <https://jobsaicopilot.com/sonara-ai-reviews>
- AIHawk repository and status: <https://github.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk>
- LinkedIn automation terms coverage: <https://autoapplytools.com/is-auto-apply-against-linkedin-rules>
- Welcome to the Jungle/Otta: <https://otta.com/>, <https://help.welcometothejungle.com/en/filter-your-job-search-on-welcome-to-the-jungle>
- Wellfound: <https://wellfound.com/>, <https://wellfound.com/recruit/pricing>
- Final Round AI pricing: <https://www.finalroundai.com/blog/final-round-ai-pricing>, <https://www.finalroundai.com/interview-copilot>
- Google Interview Warmup status: <https://theinterviewcopilot.com/blog/google-interview-warmup-alternatives>
- Israel market/source context: AllJobs, Drushim, JobMaster, JobNet, GeekTime, Janglo, Nefesh B'Nefesh, Comeet public pages; Similarweb Israel jobs ranking; Oleh Jobs guide.
- Source APIs/robots checked directly: Greenhouse board API, Lever postings API, Ashby posting API, Comeet careers API error response, robots.txt for AllJobs/Drushim/JobMaster/JobNet/GeekTime/Janglo/Comeet.

## 9. Limitations of this study

- Pricing changes frequently; the numbers are a snapshot and should not be presented as contractual.
- Several vendors use dark patterns or region-specific pricing; we quote the public page and note uncertainty.
- We did not create accounts or test paid features hands-on. This is a desk study.
- Competitor claims about outcomes are not independently verified.
- Legal statements are summaries of public terms, not legal advice.
