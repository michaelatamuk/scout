import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "../api";
import { Button, Empty, Icon, InlineError, Markdown, Pill, ScoreRing, SectionHead, Spinner, StatePill } from "../components";
import { relative, salary, titleCase, verdictClass } from "../format";
import { href, navigate } from "../router";
import type { Document, Job, Match } from "../types";

export function JobsView() {
  const queryClient = useQueryClient();
  const [q, setQ] = useState("");
  const [remote, setRemote] = useState("");
  const [scope, setScope] = useState("relevant");
  const [url, setUrl] = useState("");
  const [importOpen, setImportOpen] = useState(false);
  const jobs = useQuery<{ items: Job[]; total: number }>({
    queryKey: ["jobs", q, remote, scope],
    queryFn: () => api.get(`/api/jobs?q=${encodeURIComponent(q)}&remote=${encodeURIComponent(remote)}&scope=${encodeURIComponent(scope)}&limit=100`),
  });
  const importJob = useMutation({
    mutationFn: () => api.post("/api/jobs/import", { url }),
    onSuccess: () => { setUrl(""); setImportOpen(false); queryClient.invalidateQueries({ queryKey: ["jobs"] }); },
  });
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Discovery → decision</div>
          <h1>Jobs</h1>
          <p>Scout's evaluated roles. Each one has a ready score, a potential score, and evidence from both the posting and your facts.</p>
        </div>
        <div className="actions">
          <Button variant="ghost" onClick={() => setImportOpen(!importOpen)}><Icon name="link" size={16} /> Paste job link</Button>
          <Button variant="primary" href="/agent"><Icon name="spark" size={16} /> Ask Scout</Button>
        </div>
      </div>

      {importOpen && (
        <div className="card" style={{ marginBottom: 16 }}>
          <SectionForm url={url} setUrl={setUrl} onSubmit={() => importJob.mutate()} pending={importJob.isPending} />
          <InlineError error={importJob.error} />
        </div>
      )}

      <div className="card" style={{ padding: 12, marginBottom: 14 }}>
        <div className="row wrap">
          <div className="field grow"><label>Search</label><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Title, company, skill" /></div>
          <div className="field"><label>Mode</label><select value={remote} onChange={(e) => setRemote(e.target.value)}><option value="">Any</option><option value="hybrid">Hybrid</option><option value="remote">Remote</option><option value="onsite">On-site</option></select></div>
          <div className="field"><label>View</label><select value={scope} onChange={(e) => setScope(e.target.value)}><option value="relevant">Relevant to me</option><option value="all">All jobs</option></select></div>
          <div className="small muted" style={{ alignSelf: "end", paddingBottom: 9 }}>{jobs.data?.total ?? 0} {scope === "relevant" ? "relevant" : "total"} roles</div>
        </div>
      </div>

      {jobs.isLoading && <Spinner label="Loading jobs" />}
      {jobs.error && <InlineError error={jobs.error} />}
      {(jobs.data?.items || []).length === 0 && !jobs.isLoading ? (
        <Empty title="No jobs yet" action={<Button variant="primary" onClick={() => setImportOpen(true)}>Paste a job link</Button>}>
          Configure a fetchable source, run a market-scan mission, or paste a job URL.
        </Empty>
      ) : (
        <div className="card flush">
          {(jobs.data?.items || []).map((job) => (
            <a key={job.id} href={href(`/jobs/${job.id}`)} className="job-row" style={{ textDecoration: "none", color: "inherit" }}>
              <ScoreRing score={job.match?.score ?? 0} potential={job.match?.potential ?? 0} verdict={job.match?.verdict} size={54} />
              <div>
                <div className="row wrap"><span className="job-title">{job.title}</span><span className="small muted">{job.company}</span></div>
                <div className="job-meta">{job.location || "Location not stated"} · {titleCase(job.remote_mode)} · {salary(job.salary)} · {relative(job.posted_at)}</div>
                {job.match?.summary && <div className="job-why">{job.match.summary}</div>}
              </div>
              <div className="job-actions">
                <StatePill state={job.match?.verdict} />
                <Icon name="chevron" size={15} />
              </div>
            </a>
          ))}
        </div>
      )}
    </>
  );
}

function SectionForm({ url, setUrl, onSubmit, pending }: { url: string; setUrl: (v: string) => void; onSubmit: () => void; pending: boolean }) {
  return (
    <>
      <div className="field"><label>Job URL</label><input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://company.com/jobs/..." /></div>
      <div className="actions" style={{ marginTop: 10 }}><Button variant="primary" onClick={onSubmit} disabled={!url.trim() || pending}>{pending ? "Importing…" : "Import"}</Button><span className="small muted">Restricted hosts store the URL and pasted text; Scout never crawls LinkedIn/Indeed.</span></div>
    </>
  );
}

export function JobView({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"match" | "posting" | "tailor">("match");
  const [docs, setDocs] = useState<Document[]>([]);
  const [notice, setNotice] = useState("");
  const [reason, setReason] = useState("wrong role");
  const job = useQuery<Job>({ queryKey: ["job", id], queryFn: () => api.get(`/api/jobs/${id}`) });
  const match = useQuery<Match>({ queryKey: ["match", id], queryFn: () => api.get(`/api/jobs/${id}/match`) });
  const skillFacts = useQuery<{ items: any[] }>({ queryKey: ["facts", "skill"], queryFn: () => api.get("/api/facts?kind=skill") });
  const recompute = useMutation({
    mutationFn: () => api.post(`/api/jobs/${id}/match`),
    onSuccess: () => {
      setNotice("Score recomputed with your current facts.");
      queryClient.invalidateQueries({ queryKey: ["job", id] });
      queryClient.invalidateQueries({ queryKey: ["match", id] });
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
  const state = useMutation({
    mutationFn: (inbox_state: string) => api.patch(`/api/jobs/${id}/state`, { inbox_state }),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const application = useMutation({
    mutationFn: () => api.post(`/api/jobs/${id}/application`, { job_id: id, state: "shortlisted" }),
    onSuccess: (data: any) => navigate(`/applications/${data.id}`),
  });
  const feedback = useMutation({
    mutationFn: (payload: { signal: string; reasons: string[] }) => api.post(`/api/jobs/${id}/feedback`, payload),
    onSuccess: () => { setNotice("Feedback saved. Scout will use it."); queryClient.invalidateQueries(); },
  });
  const tailor = useMutation({
    mutationFn: () => api.post<{ documents: Document[] }>(`/api/jobs/${id}/tailor`, { kinds: ["cv", "cover_letter"], use_model: true }),
    onSuccess: (data) => { setDocs(data.documents || []); setTab("tailor"); setNotice("Draft created. Review the claims and diff, then approve the export."); },
  });
  const approve = useMutation({
    mutationFn: (documentId: string) => api.post(`/api/generated-documents/${documentId}/approve-export`, { formats: ["md", "html", "pdf"] }),
    onSuccess: () => { setNotice("Approved and exported. The application now has the exact document version."); queryClient.invalidateQueries(); },
  });

  if (job.isLoading) return <Spinner label="Reading job" />;
  if (job.error || !job.data) return <Empty title="Job not found"><a href={href("/jobs")}>Back to jobs</a></Empty>;
  const j = job.data;
  const m = match.data || j.match;
  const evidence = (match.data?.evidence || j.evidence || m?.evidence || []) as any[];
  const skillEvidence = evidence.filter((item: any) => ["must_have", "nice_to_have"].includes(item.kind) && item.job_quote);
  const totalWeight = skillEvidence.reduce((sum: number, item: any) => sum + Math.abs(Number(item.weight || 0)), 0) || 1;
  const supportedWeight = skillEvidence.reduce((sum: number, item: any) => sum + (item.polarity === "support" ? Math.abs(Number(item.weight || 0)) : 0), 0);
  return (
    <>
      <div className="page-head">
        <div>
          <div className="row wrap" style={{ marginBottom: 6 }}><Pill>{j.source?.name || "job"}</Pill><span className="small muted">{relative(j.posted_at)} · {j.status}</span></div>
          <h1>{j.title}</h1>
          <p>{j.company} · {j.location || "Location not stated"} · {titleCase(j.remote_mode)} · {salary(j.salary)}</p>
        </div>
        <div className="actions">
          <select value={reason} onChange={(e) => setReason(e.target.value)} title="Reason for rejecting this role">
            <option value="wrong role">wrong role</option>
            <option value="location">location</option>
            <option value="salary">salary</option>
            <option value="seniority">seniority</option>
            <option value="stack">stack</option>
            <option value="company">company</option>
          </select>
          <Button variant="ghost" onClick={() => feedback.mutate({ signal: "good", reasons: [] })}><Icon name="check" size={15} /> Good fit</Button>
          <Button variant="ghost" onClick={() => feedback.mutate({ signal: "bad", reasons: [reason] })}>Not for me</Button>
          <Button variant="ghost" onClick={() => recompute.mutate()} disabled={recompute.isPending}>{recompute.isPending ? "Recomputing…" : "Recompute score"}</Button>
          <Button variant="ghost" onClick={() => state.mutate("shortlisted")}><Icon name="star" size={15} /> Shortlist</Button>
          <Button variant="ghost" onClick={() => state.mutate("hidden")}>Hide</Button>
          <Button variant="primary" onClick={() => application.mutate()} disabled={application.isPending}>Start application</Button>
        </div>
      </div>

      <div className="grid jobs">
        <div>
          <div className="card">
            <div className="between">
              <div className="row"><ScoreRing score={m?.score ?? 0} potential={m?.potential} verdict={m?.verdict} size={72} /><div><h2 style={{ fontSize: 22 }}>{m?.verdict || "Not scored"}</h2><div className="small muted">ready {m?.score ?? 0} · potential {m?.potential ?? 0}</div></div></div>
              <Button variant="primary" onClick={() => tailor.mutate()} disabled={tailor.isPending}><Icon name="file" size={15} /> {tailor.isPending ? "Drafting…" : "Tailor CV + letter"}</Button>
            </div>
            {m?.summary && <p className="serif" style={{ fontSize: 18, marginTop: 18 }}>{m.summary}</p>}
            {notice && <div className="card soft" style={{ marginTop: 12 }}><span className="small">{notice}</span></div>}
            <InlineError error={tailor.error || approve.error || application.error || feedback.error} />
            <div className="tabs">
              <button className={`tab ${tab === "match" ? "active" : ""}`} onClick={() => setTab("match")}>Match evidence</button>
              <button className={`tab ${tab === "posting" ? "active" : ""}`} onClick={() => setTab("posting")}>Posting</button>
              <button className={`tab ${tab === "tailor" ? "active" : ""}`} onClick={() => setTab("tailor")}>Tailor ({docs.length})</button>
            </div>
            {tab === "match" && <MatchPanel match={m} jobId={id} />}
            {tab === "posting" && <Markdown text={j.description_md || j.description_text || "No description stored."} />}
            {tab === "tailor" && <TailorPanel docs={docs} onApprove={(documentId) => approve.mutate(documentId)} />}
          </div>
        </div>

        <aside className="stack">
          <section className="card">
            <SectionHead eyebrow="Your skills" title={`${(skillFacts.data?.items || []).length} confirmed`} aside={<a className="small" href={href("/profile")}>Edit →</a>} />
            {(skillFacts.data?.items || []).length === 0 ? <p className="small muted">No confirmed skill facts yet. Scout cannot support skill requirements until you add them in Profile.</p> : (
              <div className="row wrap">{(skillFacts.data?.items || []).map((item: any) => <Pill key={item.id} tone="good">{item.title}</Pill>)}</div>
            )}
          </section>
          <section className="card">
            <SectionHead eyebrow="Why this score" title="Components" />
            <p className="small muted" style={{ marginTop: -4 }}>Skills is 35 of 100 points. It checks how many posting requirements your confirmed facts support. The rest is experience, location, salary, language and authorization.</p>
            <div className="bars">
              {(m?.components || []).map((component) => (
                <div key={component.key} style={{ marginBottom: 10 }}>
                  <div className="bar-row">
                    <span>{component.label}</span>
                    <span className="bar"><i style={{ width: `${Math.round(100 * component.awarded / Math.max(1, component.max))}%` }} /></span>
                    <strong>{component.awarded}/{component.max}</strong>
                  </div>
                  {component.detail && <div className="small muted" style={{ marginTop: 2 }}>{component.detail}</div>}
                  {component.key === "skills" && component.awarded < 12 && <a className="small" href={href("/profile")}>Add confirmed skills in Profile →</a>}
                  {component.key === "role" && <a className="small" href={href("/profile")}>Edit target roles →</a>}
                  {component.key === "authorization" && <a className="small" href={href("/profile")}>Set work authorization →</a>}
                  {component.key === "experience" && <a className="small" href={href("/profile")}>Add dates to experience →</a>}
                  {component.key === "location" && <a className="small" href={href("/profile")}>Edit preferred cities →</a>}
                  {component.key === "salary" && <a className="small" href={href("/profile")}>Set optional salary floor →</a>}
                </div>
              ))}
            </div>
            <div className="between small" style={{ marginTop: 6 }}>
              <span className="muted">Ready score</span>
              <strong>{m?.score ?? 0} / 100</strong>
            </div>
            {(() => {
              const skills = (m?.components || []).find((item: any) => item.key === "skills");
              if (!skills || skills.awarded >= 12) return null;
              return <p className="small" style={{ marginBottom: 0 }}>Only {skills.awarded}/35 comes from skills. The rest is location, seniority and salary — not evidence that you can do the job.</p>;
            })()}
            <details style={{ marginTop: 10 }}>
              <summary className="small muted">Show requirement math</summary>
              <p className="small muted">
                35 skill points × supported requirement weight / total weight. {supportedWeight} of {totalWeight} weight is supported, so the skill part is {Math.round(35 * supportedWeight / totalWeight)} points. This is weighted coverage, not a count of skills.
              </p>
              <div className="stack" style={{ gap: 8 }}>
                {skillEvidence.map((item: any, index: number) => (
                  <div key={`${item.requirement_id}-${index}`} className="small" style={{ borderTop: "1px dashed var(--line)", paddingTop: 7 }}>
                    <div className="between">
                      <strong>{item.kind === "must_have" ? "Must-have" : "Nice-to-have"} · {item.polarity === "support" ? "supported" : "missing"}</strong>
                      <span className="muted">weight {item.weight}</span>
                    </div>
                    <div className="muted">{String(item.job_quote || "").slice(0, 240)}</div>
                    <div className="faint">{item.explanation}</div>
                  </div>
                ))}
              </div>
            </details>
          </section>
          <section className="card">
            <SectionHead eyebrow="Posting" title="Source" />
            <div className="stack small">
              <div className="between"><span className="muted">source</span><span>{j.source?.name || "manual"}</span></div>
              <div className="between"><span className="muted">apply</span><a href={j.apply_url || j.url} target="_blank" rel="noreferrer noopener">open original ↗</a></div>
              <div className="between"><span className="muted">seniority</span><span>{j.seniority || "unknown"}</span></div>
              <div className="between"><span className="muted">visa</span><span>{j.visa_sponsorship || "not stated"}</span></div>
            </div>
          </section>
          <section className="card clay">
            <div className="eyebrow">Trust</div>
            <p className="small" style={{ margin: 0 }}>Scout does not submit applications. It prepares the exact document versions and opens the ATS page; you submit.</p>
          </section>
        </aside>
      </div>
    </>
  );
}

function MatchPanel({ match, jobId }: { match?: Match | null; jobId: string }) {
  const queryClient = useQueryClient();
  const addSkill = useMutation({
    mutationFn: async (skill: string) => {
      await api.post("/api/facts", {
        kind: "skill",
        title: skill,
        detail: `Confirmed skill: ${skill}`,
      });
      return api.post(`/api/jobs/${jobId}/match`);
    },
    onSuccess: () => queryClient.invalidateQueries(),
  });
  if (!match) return <p className="muted">No match yet. Ask Scout to explain this role.</p>;
  const groups = ["support", "gap", "risk"];
  return (
    <div className="evidence-list">
      {groups.map((polarity) => {
        const rows = (match.evidence || []).filter((e) => e.polarity === polarity);
        if (!rows.length) return null;
        return (
          <div key={polarity}>
            <div className="eyebrow" style={{ marginTop: 12 }}>{polarity}</div>
            {rows.slice(0, 7).map((e) => (
              <div className={`evidence ${polarity}`} key={e.id}>
                {e.job_quote && <div className="job-line">“{e.job_quote}”</div>}
                {e.fact_quote && <div className="fact-line">Your evidence: {e.fact_quote}</div>}
                <div className="small muted">{e.explanation}</div>
                {polarity === "gap" && e.skill && (
                  <Button variant="quiet" onClick={() => addSkill.mutate(String(e.skill))} disabled={addSkill.isPending}>
                    I have {e.skill} — add as skill
                  </Button>
                )}
              </div>
            ))}
          </div>
        );
      })}
      <InlineError error={addSkill.error} />
      {(!match.evidence || match.evidence.length === 0) && <p className="muted">No evidence rows; the posting may be too short.</p>}
    </div>
  );
}

function TailorPanel({ docs, onApprove }: { docs: Document[]; onApprove: (id: string) => void }) {
  if (!docs.length) return <p className="muted">No draft yet. Use “Tailor CV + letter”.</p>;
  return (
    <div className="stack">
      {docs.map((doc) => (
        <div className="card" key={doc.id}>
          <div className="between"><div><strong>{doc.title}</strong><div className="small muted">{doc.kind} · v{doc.version} · {doc.model_provider}</div></div><Button variant="primary" onClick={() => onApprove(doc.id)}>Approve & export</Button></div>
          <div className="row wrap small" style={{ margin: "8px 0" }}>
            <Pill tone={(doc.claims || []).some((c) => c.validation === "rejected") ? "bad" : "good"}>{doc.claims?.length || 0} claims</Pill>
            {(doc.warnings || []).map((w) => <span className="small muted" key={w}>{w}</span>)}
          </div>
          <div className="diff">
            {((String(doc.diff?.unified || "")).split("\n")).slice(0, 60).map((line: string, index: number) => (
              <div key={index} className={line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : line.startsWith("@@") ? "hunk" : ""}>{line || " "}</div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
