import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, Empty, Icon, InlineError, Markdown, Pill, SectionHead, Spinner, StatePill } from "../components";
import { date, relative, salary, time } from "../format";
import { href } from "../router";
import type { Application } from "../types";

const STATES = ["discovered", "shortlisted", "tailoring", "approved", "applied", "screening", "interview", "offer", "rejected", "withdrawn"];

export function ApplicationsView() {
  const queryClient = useQueryClient();
  const apps = useQuery<{ items: Application[] }>({ queryKey: ["applications"], queryFn: () => api.get("/api/applications") });
  const inbox = useQuery<any>({ queryKey: ["inbox"], queryFn: () => api.get("/api/inbox") });
  const importEmail = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      const response = await fetch("/api/inbox/import", { method: "POST", body: form, headers: { "X-Scout-Client": "web" } });
      const data = await response.json();
      if (!response.ok) throw new Error(data?.error?.message || "Import failed");
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const sync = useMutation({
    mutationFn: () => api.post("/api/inbox/sync"),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const items = apps.data?.items || [];
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Tracker as a mission view</div>
          <h1>Applications</h1>
          <p>Every application, next action, exact document version, deadline, and event. Scout owns the next step; you approve the outbound.</p>
        </div>
        <Button variant="ghost" href="/jobs"><Icon name="briefcase" size={16} /> Find a role</Button>
      </div>
      {apps.isLoading && <Spinner label="Loading applications" />}
      {apps.error && <InlineError error={apps.error} />}
      {items.length === 0 && !apps.isLoading ? (
        <Empty title="No applications yet" action={<Button variant="primary" href="/jobs">Open a job</Button>}>
          Start an application from a role. Scout will create the mission, prepare documents, and ask for approval.
        </Empty>
      ) : (
        <div className="card flush">
          <table className="table">
            <thead><tr><th>Role</th><th>State</th><th>Next action</th><th>Deadline</th><th>Docs</th><th>Updated</th></tr></thead>
            <tbody>
              {items.map((app) => (
                <tr key={app.id} style={{ cursor: "pointer" }} onClick={() => (window.location.hash = `#/applications/${app.id}`)}>
                  <td><strong>{app.job_title || app.job?.title}</strong><div className="small muted">{app.job_company || app.job?.company}</div></td>
                  <td><StatePill state={app.state} /></td>
                  <td>{app.next_action || <span className="muted">none</span>}<div className="small muted">{app.next_action_at ? date(app.next_action_at) : ""}</div></td>
                  <td>{app.deadline_at ? date(app.deadline_at) : <span className="muted">—</span>}</td>
                  <td>{app.documents?.length || 0}</td>
                  <td className="small muted">{relative(app.updated_at || app.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <SectionHead
        eyebrow="Inbox"
        title="Employer messages"
        aside={
          <div className="row wrap">
            <label className="small" style={{ cursor: "pointer" }}>
              <input
                type="file"
                accept=".eml"
                style={{ display: "none" }}
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) importEmail.mutate(file);
                }}
              />
              Import .eml
            </label>
            <Button variant="quiet" onClick={() => sync.mutate()} disabled={sync.isPending}>Sync IMAP</Button>
          </div>
        }
      />
      <div className="card flush">
        {(inbox.data?.items || []).length === 0 ? (
          <div className="list-row"><span className="muted">No employer messages yet. Import an .eml file or configure IMAP.</span></div>
        ) : (
          (inbox.data?.items || []).slice(0, 8).map((email: any) => (
            <div className="list-row" key={email.id}>
              <Pill tone={email.status === "linked" ? "good" : ""}>{email.status}</Pill>
              <div className="grow">
                <div className="job-title">{email.subject}</div>
                <div className="job-meta">{email.from_address} · {relative(email.received_at || email.created_at)}</div>
              </div>
            </div>
          ))
        )}
      </div>
      <InlineError error={importEmail.error || sync.error} />
    </>
  );
}

export function ApplicationView({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const [target, setTarget] = useState("");
  const [note, setNote] = useState("");
  const [due, setDue] = useState("");
  const app = useQuery<Application>({ queryKey: ["application", id], queryFn: () => api.get(`/api/applications/${id}`) });
  const pack = useQuery<any>({ queryKey: ["application-package", id], queryFn: () => api.get(`/api/applications/${id}/package`) });
  const transition = useMutation({
    mutationFn: () => api.post(`/api/applications/${id}/transition`, { state: target, note }),
    onSuccess: () => { setNote(""); queryClient.invalidateQueries(); },
  });
  const followup = useMutation({
    mutationFn: () => api.post(`/api/applications/${id}/followups`, { due_at: new Date(due).toISOString(), kind: "follow_up", note }),
    onSuccess: () => { setDue(""); queryClient.invalidateQueries(); },
  });
  if (app.isLoading) return <Spinner label="Reading application" />;
  if (app.error || !app.data) return <Empty title="Application not found"><a href={href("/applications")}>Back</a></Empty>;
  const a = app.data;
  const nextState = STATES.filter((s) => s !== a.state);
  return (
    <>
      <div className="page-head">
        <div>
          <div className="row wrap" style={{ marginBottom: 6 }}><StatePill state={a.state} /><span className="small muted">updated {relative(a.updated_at || a.created_at)}</span></div>
          <h1>{a.job_title || a.job?.title || "Application"}</h1>
          <p>{a.job_company || a.job?.company} · {a.job_location || a.job?.location} · {salary(a.job?.salary)}</p>
        </div>
        <div className="actions">
          <Button variant="ghost" href={`/jobs/${a.job_id}`}>Open job</Button>
          {a.job?.url && <Button variant="ghost" onClick={() => window.open(a.job?.apply_url || a.job?.url, "_blank")}>Open ATS ↗</Button>}
        </div>
      </div>

      <div className="grid sidebar">
        <div className="stack">
          <section className="card">
            <SectionHead eyebrow="Next step" title="Move it forward" />
            <div className="grid-form">
              <div className="field"><label>State</label><select value={target || a.state} onChange={(e) => setTarget(e.target.value)}>{STATES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}</select></div>
              <div className="field"><label>Note</label><input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Submitted via Greenhouse; confirmation #…" /></div>
            </div>
            <div className="actions" style={{ marginTop: 10 }}>
              <Button variant="primary" disabled={!target || target === a.state || transition.isPending} onClick={() => transition.mutate()}>Update state</Button>
              <span className="small muted">Applied requires exported documents + an executed approval.</span>
            </div>
            <InlineError error={transition.error} />
          </section>

          <section className="card">
            <SectionHead
              eyebrow="Application package"
              title="Ready to submit"
              aside={<Button variant="quiet" onClick={() => {
                const lines = (pack.data?.answers || []).map((item: any) => `${item.question}\n${item.answer}`);
                navigator.clipboard?.writeText(lines.join("\n\n"));
              }}>Copy answers</Button>}
            />
            {pack.isLoading ? <Spinner label="Preparing package" /> : (
              <div className="stack">
                {(pack.data?.answers || []).map((item: any) => (
                  <div key={item.question} style={{ padding: "8px 0", borderBottom: "1px dashed var(--line)" }}>
                    <div className="between"><strong className="small">{item.question}</strong><button className="pill plain" onClick={() => navigator.clipboard?.writeText(item.answer)}>copy</button></div>
                    <div className="small muted">{item.answer}</div>
                    <div className="small faint">{item.source}</div>
                  </div>
                ))}
                <div className="small muted">{(pack.data?.checklist || []).join(" · ")}</div>
                <div className="small muted">{(pack.data?.documents || []).length} document version(s) available.</div>
              </div>
            )}
            <InlineError error={pack.error} />
          </section>

          <section className="card">
            <SectionHead eyebrow="Timeline" title="Events" />
            {(a.events || []).slice().reverse().map((event: any) => (
              <div key={event.id} style={{ padding: "9px 0", borderBottom: "1px dashed var(--line)" }}>
                <div className="between"><strong className="small">{event.action}</strong><span className="small faint">{time(event.created_at)}</span></div>
                <div className="small muted">{event.note || `${event.from_state || "—"} → ${event.to_state || "—"}`}</div>
              </div>
            ))}
          </section>

          <section className="card">
            <SectionHead eyebrow="Follow-up" title="Schedule" />
            <div className="row wrap">
              <div className="field grow"><label>Due</label><input type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} /></div>
              <Button variant="primary" disabled={!due || followup.isPending} onClick={() => followup.mutate()}>Schedule</Button>
            </div>
            <InlineError error={followup.error} />
          </section>
        </div>

        <aside className="stack">
          <section className="card">
            <SectionHead eyebrow="Documents sent" title={`${a.documents?.length || 0} versions`} />
            {(a.documents || []).length === 0 ? <p className="muted small">No documents recorded. Export when ready.</p> : (a.documents || []).map((doc: any) => (
              <div key={doc.id} style={{ padding: "8px 0", borderBottom: "1px dashed var(--line)" }}>
                <div className="between"><span className="small">{doc.role} · v{doc.version}</span><StatePill state={doc.status} /></div>
                <div className="small faint mono">{doc.sha256?.slice(0, 16)}…</div>
                <a className="small" href={href(`/documents/${doc.document_id}`)}>Open document →</a>
              </div>
            ))}
          </section>
          <section className="card">
            <SectionHead eyebrow="Deadline" title="Key dates" />
            <div className="small stack">
              <div className="between"><span className="muted">applied</span><span>{date(a.applied_at) || "—"}</span></div>
              <div className="between"><span className="muted">deadline</span><span>{date(a.deadline_at) || "—"}</span></div>
              <div className="between"><span className="muted">confirmation</span><span>{a.confirmation_ref || "—"}</span></div>
              <div className="between"><span className="muted">channel</span><span>{a.channel || "—"}</span></div>
            </div>
          </section>
          <section className="card soft">
            <div className="eyebrow">Scout's role</div>
            <p className="small" style={{ margin: 0 }}>Scout prepares and records. It never submits. When you open the ATS and submit, tell Scout so the record and follow-up are honest.</p>
          </section>
        </aside>
      </div>
    </>
  );
}
