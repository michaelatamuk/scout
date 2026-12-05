import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, Empty, Icon, InlineError, Markdown, Pill, SectionHead, Spinner, StatePill } from "../components";
import { relative, time } from "../format";
import { href } from "../router";
import type { Document } from "../types";

export function DocumentsView() {
  const docs = useQuery<{ items: Document[] }>({ queryKey: ["documents"], queryFn: () => api.get("/api/generated-documents") });
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Evidence-linked artifacts</div>
          <h1>Documents</h1>
          <p>Every generated CV, letter, and answer has a claim ledger. Approved and exported versions are immutable.</p>
        </div>
        <Button variant="ghost" href="/jobs"><Icon name="briefcase" size={16} /> Tailor from a job</Button>
      </div>
      {docs.isLoading && <Spinner label="Loading documents" />}
      {docs.error && <InlineError error={docs.error} />}
      {(docs.data?.items || []).length === 0 && !docs.isLoading ? (
        <Empty title="No documents yet" action={<Button variant="primary" href="/jobs">Open a job</Button>}>
          Tailor a CV or cover letter from a role. Scout will show the diff, claims, and evidence before approval.
        </Empty>
      ) : (
        <div className="card flush">
          {(docs.data?.items || []).map((doc) => (
            <a key={doc.id} href={href(`/documents/${doc.id}`)} className="list-row" style={{ textDecoration: "none", color: "inherit" }}>
              <div className="avatar">{doc.kind === "cv" ? "CV" : doc.kind === "cover_letter" ? "CL" : "D"}</div>
              <div className="grow"><div className="job-title">{doc.title}</div><div className="job-meta">{doc.kind} · v{doc.version} · {doc.model_provider || "rules"} · {relative(doc.created_at)}</div></div>
              <StatePill state={doc.status} />
              <Icon name="chevron" size={14} />
            </a>
          ))}
        </div>
      )}
    </>
  );
}

export function DocumentView({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"preview" | "claims" | "diff" | "versions">("preview");
  const [notice, setNotice] = useState("");
  const doc = useQuery<Document>({ queryKey: ["document", id], queryFn: () => api.get(`/api/generated-documents/${id}`) });
  const validate = useMutation({
    mutationFn: () => api.post<any>(`/api/generated-documents/${id}/validate`),
    onSuccess: (data) => { setNotice(data.claims?.some((c: any) => c.validation === "rejected") ? "Validation found rejected claims. Fix before approving." : "Validation complete."); queryClient.invalidateQueries(); },
  });
  const confirm = useMutation({
    mutationFn: (claimId: string) => api.post(`/api/generated-documents/${id}/claims/${claimId}/confirm`, { note: "Confirmed in the UI" }),
    onSuccess: () => { setNotice("Claim confirmed."); queryClient.invalidateQueries(); },
  });
  const approve = useMutation({
    mutationFn: () => api.post<any>(`/api/generated-documents/${id}/approve-export`, { formats: ["md", "html", "pdf"] }),
    onSuccess: (data) => { setNotice("Approved and exported. Exact versions are now on the application."); queryClient.invalidateQueries(); },
  });
  if (doc.isLoading) return <Spinner label="Reading document" />;
  if (doc.error || !doc.data) return <Empty title="Document not found"><a href={href("/documents")}>Back</a></Empty>;
  const d = doc.data;
  const claims = d.claims || [];
  const rejected = claims.filter((c: any) => c.validation === "rejected");
  return (
    <>
      <div className="page-head">
        <div>
          <div className="row wrap" style={{ marginBottom: 6 }}><StatePill state={d.status} /><span className="small muted">{d.kind} · v{d.version} · {d.model_provider || "rules"}</span></div>
          <h1>{d.title}</h1>
          <p>{claims.length} claims · {rejected.length} rejected · {d.exports?.length || 0} exports</p>
        </div>
        <div className="actions">
          <Button variant="ghost" onClick={() => validate.mutate()} disabled={validate.isPending}>Validate claims</Button>
          <Button variant="primary" onClick={() => approve.mutate()} disabled={approve.isPending || rejected.length > 0}>Approve & export</Button>
        </div>
      </div>
      {notice && <div className="card soft" style={{ marginBottom: 12 }}><span className="small">{notice}</span></div>}
      <InlineError error={validate.error || approve.error} />
      {rejected.length > 0 && <div className="inline-error"><Icon name="alert" size={15} />{rejected.length} rejected claim(s) block approval. Review the claims tab.</div>}

      <div className="grid sidebar">
        <section className="card">
          <div className="tabs">
            <button className={`tab ${tab === "preview" ? "active" : ""}`} onClick={() => setTab("preview")}>Preview</button>
            <button className={`tab ${tab === "claims" ? "active" : ""}`} onClick={() => setTab("claims")}>Claims ({claims.length})</button>
            <button className={`tab ${tab === "diff" ? "active" : ""}`} onClick={() => setTab("diff")}>Diff</button>
            <button className={`tab ${tab === "versions" ? "active" : ""}`} onClick={() => setTab("versions")}>Versions</button>
          </div>
          {tab === "preview" && <Markdown text={d.content_md} />}
          {tab === "claims" && (
            <div className="stack">
              {claims.map((claim: any) => (
                <div className={`claim ${claim.validation}`} key={claim.id}>
                  <div className="claim-text">{claim.text}</div>
                  <div className="claim-meta">{claim.section} · {claim.validation}{claim.explanation ? ` · ${claim.explanation}` : ""}</div>
                  {(claim.facts || []).map((fact: any) => <div className="quote" key={fact.id}>{fact.quote || fact.detail}<small>{fact.kind} · {fact.organization || fact.title}</small></div>)}
                  {claim.validation === "needs_review" && !claim.confirmation && <Button variant="quiet" onClick={() => confirm.mutate(claim.id)}>Confirm wording</Button>}
                  {claim.confirmation && <div className="small" style={{ color: "var(--ok)" }}>Confirmed by {claim.confirmation.actor}</div>}
                </div>
              ))}
              {claims.length === 0 && <p className="muted">No claims recorded.</p>}
            </div>
          )}
          {tab === "diff" && (
            <div className="diff">
              {((String(d.diff?.unified || "No diff stored.")).split("\n")).map((line: string, index: number) => (
                <div key={index} className={line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : line.startsWith("@@") ? "hunk" : ""}>{line || " "}</div>
              ))}
            </div>
          )}
          {tab === "versions" && (
            <div className="stack">
              {(d.versions || []).map((v: any) => <div className="list-row" key={v.id}><StatePill state={v.status} /><div className="grow"><strong>v{v.version}</strong><div className="small muted">{time(v.created_at)}</div></div><a className="small" href={href(`/documents/${v.id}`)}>Open</a></div>)}
            </div>
          )}
        </section>
        <aside className="stack">
          <section className="card">
            <SectionHead eyebrow="Provenance" title="Versions & hashes" />
            <div className="small stack">
              <div className="between"><span className="muted">content sha</span><span className="mono">{d.content_sha256?.slice(0, 14) || "—"}…</span></div>
              <div className="between"><span className="muted">status</span><StatePill state={d.status} /></div>
              <div className="between"><span className="muted">exports</span><span>{d.exports?.length || 0}</span></div>
            </div>
            {(d.exports || []).map((e: any) => <div className="small" key={e.id}>{e.format} · <span className="mono">{e.sha256?.slice(0, 12)}…</span></div>)}
          </section>
          <section className="card clay">
            <div className="eyebrow">Approval</div>
            <p className="small" style={{ margin: 0 }}>Approve & export creates the approval record, freezes this version, writes the files, and links them to the application. The human still submits.</p>
          </section>
        </aside>
      </div>
    </>
  );
}
