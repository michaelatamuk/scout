import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, Empty, Icon, InlineError, Pill, SectionHead, Spinner } from "../components";
import { date } from "../format";
import type { Profile } from "../types";

export function ProfileView() {
  const queryClient = useQueryClient();
  const profile = useQuery<Profile>({ queryKey: ["profile"], queryFn: () => api.get("/api/profile") });
  const facts = useQuery<{ items: any[] }>({ queryKey: ["facts"], queryFn: () => api.get("/api/facts") });
  const [identity, setIdentity] = useState<any>({});
  const [prefs, setPrefs] = useState<any>({});
  const [constraints, setConstraints] = useState<any>({});
  const [importText, setImportText] = useState("");
  const [importFile, setImportFile] = useState<File | null>(null);
  const [skill, setSkill] = useState("");
  const [fact, setFact] = useState<any>({ kind: "achievement", title: "", detail: "", metric: "", organization: "", source_quote: "" });
  const [notice, setNotice] = useState("");

  const saveIdentity = useMutation({
    mutationFn: () => api.patch("/api/profile", identity),
    onSuccess: () => { setNotice("Profile saved"); queryClient.invalidateQueries(); },
  });
  const savePrefs = useMutation({
    mutationFn: () => api.put("/api/profile/preferences", prefs),
    onSuccess: () => { setNotice("Preferences saved"); queryClient.invalidateQueries(); },
  });
  const saveConstraints = useMutation({
    mutationFn: () => api.put("/api/profile/constraints", constraints),
    onSuccess: () => { setNotice("Constraints saved"); queryClient.invalidateQueries(); },
  });
  const importCv = useMutation({
    mutationFn: async () => {
      const form = new FormData();
      if (importFile) form.append("file", importFile);
      else form.append("text", importText);
      const response = await fetch("/api/profile/import", { method: "POST", body: form, headers: { "X-Scout-Client": "web" } });
      const data = await response.json();
      if (!response.ok) throw new Error(data?.error?.message || "Import failed");
      return data;
    },
    onSuccess: async (data) => {
      setNotice(`${data.proposals?.length || 0} proposals extracted. Review and accept them below.`);
      queryClient.setQueryData(["proposals"], data.proposals || []);
      setImportText("");
      setImportFile(null);
    },
  });
  const accept = useMutation({
    mutationFn: (proposals: any[]) => api.post("/api/profile/import/accept", { proposals }),
    onSuccess: () => { setNotice("Facts accepted"); queryClient.invalidateQueries(); },
  });
  const addFact = useMutation({
    mutationFn: () => api.post("/api/facts", fact),
    onSuccess: () => { setFact({ kind: "achievement", title: "", detail: "", metric: "", organization: "", source_quote: "" }); queryClient.invalidateQueries(); setNotice("Fact added"); },
  });
  const addSkill = useMutation({
    mutationFn: (title: string) => api.post("/api/facts", {
      kind: "skill",
      title: title.trim(),
      detail: `Confirmed skill: ${title.trim()}`,
    }),
    onSuccess: (_data, title) => {
      setSkill("");
      setNotice(`Skill added: ${title}`);
      queryClient.invalidateQueries();
    },
  });
  const proposals = (queryClient.getQueryData(["proposals"]) as any[]) || [];

  if (profile.isLoading) return <Spinner label="Reading profile" />;
  if (profile.error || !profile.data) return <Empty title="Profile not reachable">Start Scout with <code>scout serve</code>.</Empty>;
  const p = profile.data.profile;
  const preferences = profile.data.preferences;
  const c = profile.data.constraints;
  const skillFacts = (facts.data?.items || []).filter((item: any) => item.kind === "skill");
  const suggestions = profile.data.skill_suggestions || [];
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Scout's understanding of your career</div>
          <h1>Profile</h1>
          <p>Facts are the evidence layer. Scout can only write what these facts support. The agent can interview you for gaps; the forms are an edit surface.</p>
        </div>
        <div className="actions">
          <Pill tone="good">{profile.data.completeness?.score ?? 0}% complete</Pill>
          <Button variant="ghost" href="/agent"><Icon name="spark" size={16} /> Ask Scout to review</Button>
        </div>
      </div>
      {notice && <div className="card soft" style={{ marginBottom: 12 }}><span className="small">{notice}</span></div>}

      <div className="grid sidebar">
        <div className="stack">
          <section className="card">
            <SectionHead eyebrow="Identity" title="Who you are" />
            <div className="grid-form">
              <div className="field"><label>Name</label><input defaultValue={p.full_name} onChange={(e) => setIdentity({ ...identity, full_name: e.target.value })} /></div>
              <div className="field"><label>Headline</label><input defaultValue={p.headline} onChange={(e) => setIdentity({ ...identity, headline: e.target.value })} /></div>
              <div className="field"><label>Email</label><input defaultValue={p.email} onChange={(e) => setIdentity({ ...identity, email: e.target.value })} /></div>
              <div className="field"><label>Location</label><input defaultValue={p.location} onChange={(e) => setIdentity({ ...identity, location: e.target.value })} /></div>
              <div className="field"><label>Country</label><input defaultValue={p.country} onChange={(e) => setIdentity({ ...identity, country: e.target.value })} /></div>
              <div className="field"><label>Timezone</label><input defaultValue={p.timezone} onChange={(e) => setIdentity({ ...identity, timezone: e.target.value })} /></div>
              <div className="field"><label>LinkedIn</label><input defaultValue={p.linkedin_url} onChange={(e) => setIdentity({ ...identity, linkedin_url: e.target.value })} /></div>
              <div className="field"><label>GitHub</label><input defaultValue={p.github_url} onChange={(e) => setIdentity({ ...identity, github_url: e.target.value })} /></div>
            </div>
            <div className="actions" style={{ marginTop: 10 }}><Button variant="primary" onClick={() => saveIdentity.mutate()} disabled={saveIdentity.isPending}>Save identity</Button></div>
            <InlineError error={saveIdentity.error} />
          </section>

          <section className="card">
            <SectionHead eyebrow="Preferences" title="What you want" />
            <div className="grid-form">
              <div className="field"><label>Target role</label><input defaultValue={(preferences.target_roles || []).map((r: any) => r.title || r).join(", ")} onChange={(e) => setPrefs({ ...prefs, target_roles: e.target.value.split(",").map((x) => ({ title: x.trim() })).filter((x) => x.title) })} /></div>
              <div className="field"><label>Seniority</label><input defaultValue={(preferences.seniority || []).join(", ")} onChange={(e) => setPrefs({ ...prefs, seniority: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })} /></div>
              <div className="field"><label>Locations</label><input defaultValue={(preferences.locations || []).join(", ")} onChange={(e) => setPrefs({ ...prefs, locations: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })} /></div>
              <div className="field"><label>Remote modes</label><input defaultValue={(preferences.remote_modes || []).join(", ")} onChange={(e) => setPrefs({ ...prefs, remote_modes: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })} /></div>
              <div className="field"><label>Minimum salary</label><input type="number" defaultValue={preferences.min_salary ?? ""} onChange={(e) => setPrefs({ ...prefs, min_salary: Number(e.target.value) || null })} /></div>
              <div className="field"><label>Currency</label><input defaultValue={preferences.salary_currency} onChange={(e) => setPrefs({ ...prefs, salary_currency: e.target.value })} /></div>
            </div>
            <div className="actions" style={{ marginTop: 10 }}><Button variant="primary" onClick={() => savePrefs.mutate()} disabled={savePrefs.isPending}>Save preferences</Button></div>
            <InlineError error={savePrefs.error} />
          </section>

          <section className="card">
            <SectionHead eyebrow="Constraints" title="Hard boundaries" />
            <div className="grid-form">
              <div className="field"><label>Work authorization (country codes)</label><input defaultValue={(c.work_authorization || []).join(", ")} onChange={(e) => setConstraints({ ...constraints, work_authorization: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) })} /></div>
              <div className="field"><label>Relocation</label><select defaultValue={c.relocation} onChange={(e) => setConstraints({ ...constraints, relocation: e.target.value })}><option value="none">None</option><option value="within_country">Within country</option><option value="international">International</option></select></div>
              <div className="field"><label>Max commute (minutes)</label><input type="number" defaultValue={c.max_commute_minutes ?? ""} onChange={(e) => setConstraints({ ...constraints, max_commute_minutes: Number(e.target.value) || null })} /></div>
              <div className="field"><label>Notice period (days)</label><input type="number" defaultValue={c.notice_period_days ?? ""} onChange={(e) => setConstraints({ ...constraints, notice_period_days: Number(e.target.value) || null })} /></div>
            </div>
            <div className="actions" style={{ marginTop: 10 }}><Button variant="primary" onClick={() => saveConstraints.mutate()} disabled={saveConstraints.isPending}>Save constraints</Button></div>
            <InlineError error={saveConstraints.error} />
          </section>

          <section className="card">
            <SectionHead eyebrow="Skills" title={`${skillFacts.length} confirmed`} />
            <p className="small muted">These are the skills Scout may use as evidence. Add only skills you can defend in an interview.</p>
            {suggestions.length > 0 && (
              <div style={{ marginBottom: 12 }}>
                <div className="small muted" style={{ marginBottom: 6 }}>From your CV</div>
                <div className="row wrap">
                  {suggestions.map((item: string) => (
                    <button key={item} className="pill good" onClick={() => addSkill.mutate(item)} disabled={addSkill.isPending}>{item} +</button>
                  ))}
                </div>
              </div>
            )}
            <div className="row wrap">
              <div className="field grow"><label>Add a skill</label><input value={skill} onChange={(e) => setSkill(e.target.value)} placeholder="e.g. Python, PyTorch, Data Science" /></div>
              <Button variant="primary" onClick={() => addSkill.mutate(skill)} disabled={!skill.trim() || addSkill.isPending}>Add skill</Button>
            </div>
            <InlineError error={addSkill.error} />
            <div className="row wrap" style={{ marginTop: 10 }}>
              {skillFacts.length === 0 ? <span className="small muted">No confirmed skills yet. The matcher cannot support skill requirements until you add some.</span> : skillFacts.map((item: any) => <Pill key={item.id} tone="good">{item.title}</Pill>)}
            </div>
          </section>

          <section className="card">
            <SectionHead eyebrow="Import" title="Load LinkedIn or a CV" aside={<span className="small muted">{facts.data?.items.length || 0} facts</span>} />
            <div className="field"><label>Upload a file</label><input type="file" accept=".zip,.pdf,.docx,.txt,.md" onChange={(e) => { setImportFile(e.target.files?.[0] || null); setImportText(""); }} /></div>
            <p className="small muted">LinkedIn data export (ZIP), PDF, DOCX or text. Scout reads only the file you choose.</p>
            <details className="small muted" style={{ marginTop: 8 }}>
              <summary>or paste text instead</summary>
              <div className="field" style={{ marginTop: 8 }}><textarea value={importText} onChange={(e) => { setImportText(e.target.value); setImportFile(null); }} placeholder="Paste your CV; Scout proposes facts and quotes. Nothing is saved until you accept." /></div>
            </details>
            <div className="actions" style={{ marginTop: 8 }}><Button variant="primary" onClick={() => importCv.mutate()} disabled={(!importFile && importText.trim().length < 20) || importCv.isPending}>{importCv.isPending ? "Parsing…" : "Extract proposals"}</Button></div>
            <InlineError error={importCv.error} />
            {proposals.length > 0 && (
              <div style={{ marginTop: 12 }}>
                <div className="between"><strong>{proposals.length} proposals</strong><Button variant="primary" onClick={() => accept.mutate(proposals)}>Accept all</Button></div>
                {proposals.slice(0, 8).map((proposal, index) => (
                  <div className="evidence" key={index} style={{ marginTop: 6 }}>
                    <div className="small"><strong>{proposal.kind}</strong> · {proposal.title}</div>
                    <div className="small muted">{proposal.detail || proposal.source_quote}</div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="card">
            <SectionHead eyebrow="Evidence" title="Facts" />
            <div className="grid-form">
              <div className="field"><label>Kind</label><select value={fact.kind} onChange={(e) => setFact({ ...fact, kind: e.target.value })}><option value="achievement">achievement</option><option value="experience">experience</option><option value="skill">skill</option><option value="education">education</option><option value="project">project</option><option value="language">language</option></select></div>
              <div className="field"><label>Title</label><input value={fact.title} onChange={(e) => setFact({ ...fact, title: e.target.value })} /></div>
              <div className="field" style={{ gridColumn: "1 / -1" }}><label>Detail</label><input value={fact.detail} onChange={(e) => setFact({ ...fact, detail: e.target.value })} /></div>
              <div className="field"><label>Organization</label><input value={fact.organization} onChange={(e) => setFact({ ...fact, organization: e.target.value })} /></div>
              <div className="field"><label>Metric</label><input value={fact.metric} onChange={(e) => setFact({ ...fact, metric: e.target.value })} /></div>
              <div className="field" style={{ gridColumn: "1 / -1" }}><label>Source quote</label><input value={fact.source_quote} onChange={(e) => setFact({ ...fact, source_quote: e.target.value })} placeholder="The exact line from your CV that supports this" /></div>
            </div>
            <div className="actions" style={{ marginTop: 8 }}><Button variant="primary" onClick={() => addFact.mutate()} disabled={!fact.title.trim() || addFact.isPending}>Add fact</Button></div>
            <InlineError error={addFact.error} />
            <div className="divider" />
            {(facts.data?.items || []).map((item) => (
              <div key={item.id} style={{ padding: "8px 0", borderBottom: "1px dashed var(--line)" }}>
                <div className="row wrap"><Pill>{item.kind}</Pill><strong className="small">{item.title}</strong>{item.verified && <span className="small" style={{ color: "var(--ok)" }}>verified</span>}</div>
                {item.detail && <div className="small muted">{item.detail}</div>}
                {item.metric && <div className="small faint">metric: {item.metric}</div>}
              </div>
            ))}
          </section>
        </div>

        <aside className="stack">
          <section className="card">
            <SectionHead eyebrow="Completeness" title={`${profile.data.completeness?.score ?? 0}%`} />
            <div className="stack small">
              {(profile.data.completeness?.missing || []).length === 0 ? <span className="muted">Profile looks complete.</span> : (profile.data.completeness?.missing || []).map((item) => <div className="row" key={item}><Icon name="alert" size={14} /><span>{item}</span></div>)}
            </div>
          </section>
          <section className="card">
            <SectionHead eyebrow="CV bases" title="Documents" />
            {(profile.data.cv_bases || []).map((base: any) => (
              <div key={base.id} className="row small between"><span>{base.name}</span>{base.is_default && <Pill tone="good">default</Pill>}</div>
            ))}
            {(profile.data.cv_bases || []).length === 0 && <p className="muted small">Paste a CV to create a base.</p>}
          </section>
          <section className="card soft">
            <div className="eyebrow">Privacy</div>
            <p className="small" style={{ margin: 0 }}>Facts and documents stay on this machine. Only the model call and sources you configure leave it.</p>
          </section>
        </aside>
      </div>
    </>
  );
}
