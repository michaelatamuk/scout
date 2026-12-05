import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, Icon, InlineError, Pill, SectionHead, Spinner } from "../components";
import { href } from "../router";

export function SettingsView() {
  const queryClient = useQueryClient();
  const [key, setKey] = useState("");
  const [notice, setNotice] = useState("");
  const settings = useQuery<any>({ queryKey: ["settings"], queryFn: () => api.get("/api/settings") });
  const health = useQuery<any>({ queryKey: ["health"], queryFn: () => api.get("/api/health") });
  const outbox = useQuery<any>({ queryKey: ["outbox"], queryFn: () => api.get("/api/outbox") });
  const saveKey = useMutation({
    mutationFn: () => api.put("/api/settings/secrets/llm_api_key", { value: key }),
    onSuccess: () => { setKey(""); setNotice("Model key encrypted and stored locally."); queryClient.invalidateQueries(); },
  });
  const deleteKey = useMutation({
    mutationFn: () => api.del("/api/settings/secrets/llm_api_key"),
    onSuccess: () => { setNotice("Model key removed."); queryClient.invalidateQueries(); },
  });
  if (settings.isLoading) return <Spinner label="Reading settings" />;
  if (settings.error) return <InlineError error={settings.error} />;
  const s = settings.data;
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Local control</div>
          <h1>Settings</h1>
          <p>Scout is local-first. No telemetry. The model key is encrypted with the local key and never exported.</p>
        </div>
        <div className="actions">
          <Button variant="ghost" href="/api/ops/export"><Icon name="download" size={16} /> Export JSON</Button>
          <Button variant="ghost" href="/api/ops/backup"><Icon name="download" size={16} /> Download backup</Button>
        </div>
      </div>
      {notice && <div className="card soft" style={{ marginBottom: 12 }}><span className="small">{notice}</span></div>}
      <div className="grid sidebar">
        <div className="stack">
          <section className="card">
            <SectionHead eyebrow="Model" title={`${s.agent.provider} · ${s.agent.model}`} />
            <div className="grid-form">
              <div className="field"><label>Base URL</label><input value={s.agent.base_url} readOnly /></div>
              <div className="field"><label>Max iterations</label><input value={s.agent.max_iterations} readOnly /></div>
              <div className="field"><label>Max tool calls</label><input value={s.agent.max_tool_calls} readOnly /></div>
              <div className="field"><label>Timeout (s)</label><input value={s.agent.timeout_seconds} readOnly /></div>
            </div>
            <div className="field" style={{ marginTop: 12 }}><label>API key (write-only)</label><input type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder="Paste the DeepSeek key; it is encrypted locally" /></div>
            <div className="actions" style={{ marginTop: 10 }}>
              <Button variant="primary" onClick={() => saveKey.mutate()} disabled={!key || saveKey.isPending}>Save key</Button>
              <Button variant="quiet" onClick={() => deleteKey.mutate()}>Remove key</Button>
              {s.secrets?.find((x: any) => x.name === "llm_api_key")?.configured && <Pill tone="good">configured</Pill>}
            </div>
            <InlineError error={saveKey.error || deleteKey.error} />
          </section>

          <section className="card">
            <SectionHead eyebrow="Worker" title="Scheduled agent goals" />
            <div className="small stack">
              <div className="between"><span className="muted">enabled</span><span>{String(s.worker.enabled)}</span></div>
              <div className="between"><span className="muted">scan interval</span><span>{s.worker.scan_interval_hours}h</span></div>
              <div className="between"><span className="muted">brief time</span><span>{s.worker.brief_time}</span></div>
              <div className="between"><span className="muted">lease</span><span>{health.data?.worker?.lease?.holder || "free"}</span></div>
            </div>
          </section>

          <section className="card">
            <SectionHead eyebrow="Model data" title="What leaves the machine" />
            <p className="small muted">When you run the agent, Scout sends the goal, selected facts, job summaries, tool results, and the current draft to the configured DeepSeek endpoint. It does not send contacts, email bodies, secrets, or the whole database. Prompt/completion text is not stored beyond the visible messages.</p>
          </section>
        </div>
        <aside className="stack">
          <section className="card">
            <SectionHead eyebrow="Agent coverage" title={`${health.data?.coverage?.percent || 0}%`} />
            {(health.data?.coverage?.items || []).map((item: any) => (
              <div className="coverage-item" key={item.journey}><span className={`dot ${item.agent ? "good" : ""}`} /><span>{item.label}</span></div>
            ))}
          </section>
          <section className="card">
            <SectionHead eyebrow="Outbox" title="Recent messages" />
            {(outbox.data?.items || []).length === 0 ? <p className="small muted">No emails yet. Follow-up drafts and approved sends appear here.</p> :
              (outbox.data?.items || []).slice(0, 5).map((item: any) => (
                <div key={item.id} style={{ padding: "7px 0", borderBottom: "1px dashed var(--line)" }}>
                  <div className="row wrap"><Pill tone={item.status === "sent" ? "good" : ""}>{item.status}</Pill><strong className="small">{item.subject}</strong></div>
                  <div className="small muted">{item.to_address}</div>
                </div>
              ))}
          </section>
          <section className="card">
            <SectionHead eyebrow="Privacy" title="Local by default" />
            <div className="stack small muted">
              <span>No telemetry.</span>
              <span>SQLite + local files.</span>
              <span>Secrets encrypted; exports omit them.</span>
              <span>Delete-all is available from the CLI: <code>scout delete --yes</code>.</span>
            </div>
          </section>
          <section className="card">
            <SectionHead eyebrow="About" title={`Scout ${health.data?.version || ""}`} />
            <div className="small stack">
              <div className="between"><span className="muted">schema</span><span>{health.data?.schema_version}</span></div>
              <div className="between"><span className="muted">runtime</span><span>openjiuwen ReActAgent</span></div>
              <div className="between"><span className="muted">source</span><a href="https://github.com/michaelatamuk/scout" target="_blank" rel="noreferrer noopener">GitHub ↗</a></div>
            </div>
          </section>
        </aside>
      </div>
    </>
  );
}
