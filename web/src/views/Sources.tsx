import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, Empty, Icon, InlineError, Pill, SectionHead, Spinner, StatePill } from "../components";
import { relative } from "../format";
import type { Source } from "../types";

function sourceGroup(source: Source): string {
  const adapter = String(source.adapter || "").toLowerCase();
  if (
    ["greenhouse", "lever", "ashby", "workable", "comeet"].includes(adapter) ||
    String(source.slug || "").startsWith("greenhouse-")
  ) {
    return "company";
  }
  if (source.mode === "assisted") return "boards";
  if (source.mode === "manual") return "manual";
  return "feeds";
}

export function SourcesView() {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("backend engineer");
  const [location, setLocation] = useState("Tel Aviv");
  const [company, setCompany] = useState("");
  const [notice, setNotice] = useState("");
  const sources = useQuery<{ items: Source[] }>({ queryKey: ["sources"], queryFn: () => api.get("/api/sources") });
  const packs = useQuery<{ items: any[] }>({ queryKey: ["packs"], queryFn: () => api.get("/api/sources/packs") });
  const scan = useMutation({
    mutationFn: (id: string) => api.post(`/api/sources/${id}/scan`),
    onSuccess: () => { setNotice("Scan finished"); queryClient.invalidateQueries(); },
  });
  const enable = useMutation({
    mutationFn: (id: string) => api.patch(`/api/sources/${id}`, { enabled: true }),
    onSuccess: () => { setNotice("Source enabled. It will be scheduled on the next worker tick."); queryClient.invalidateQueries(); },
  });
  const follow = useMutation({
    mutationFn: () => api.post<any>("/api/sources/follow", { company }),
    onSuccess: (data) => {
      setCompany("");
      queryClient.invalidateQueries();
      if (data.found) {
        setNotice(`Added ${data.source.name}. Starting the first scan.`);
        scan.mutate(data.source.id);
      } else {
        setNotice(data.message || "No public board found.");
      }
    },
  });
  const link = useMutation({
    mutationFn: (id: string) => api.post<{ url: string }>(`/api/sources/${id}/search-link`, { query, location }),
    onSuccess: (data) => { setNotice("Search link ready. It opens in a new tab; Scout does not crawl it."); window.open(data.url, "_blank"); },
  });
  const items = sources.data?.items || [];
  const groups = [
    { key: "company", eyebrow: "Official ATS", title: "Company career pages", items: items.filter((s) => sourceGroup(s) === "company") },
    { key: "boards", eyebrow: "Assisted search", title: "Job boards", items: items.filter((s) => sourceGroup(s) === "boards") },
    { key: "manual", eyebrow: "Copy and paste", title: "Manual sources", items: items.filter((s) => sourceGroup(s) === "manual") },
    { key: "feeds", eyebrow: "Low volume", title: "Feeds and alerts", items: items.filter((s) => sourceGroup(s) === "feeds") },
  ].filter((group) => group.items.length > 0);
  const scheduled = items.filter((s) => s.fetchable && s.enabled).length;
  const assisted = items.filter((s) => s.mode === "assisted").length;
  const manualCount = items.filter((s) => s.mode === "manual" || s.mode === "email").length;
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Coverage, not crawling</div>
          <h1>Sources</h1>
          <p>This page is a source catalog, not a list of job results. Official company ATS pages are fetched politely; job boards are assisted because Scout never logs in, scrapes, or bypasses restrictions.</p>
        </div>
        <Button variant="ghost" href="/agent"><Icon name="spark" size={16} /> Ask Scout to repair coverage</Button>
      </div>
      {notice && <div className="card soft" style={{ marginBottom: 12 }}><span className="small">{notice}</span></div>}
      <InlineError error={scan.error || link.error || enable.error || follow.error} />

      <div className="stat-strip" style={{ marginBottom: 16 }}>
        <div className="stat"><strong>{scheduled}</strong><span>scheduled company boards</span></div>
        <div className="stat"><strong>{assisted}</strong><span>assisted job boards</span></div>
        <div className="stat"><strong>{manualCount}</strong><span>manual sources</span></div>
      </div>

      <div className="card soft" style={{ marginBottom: 16 }}>
        <div className="row" style={{ gap: 8 }}>
          <Icon name="alert" size={16} />
          <span className="small">LinkedIn is not missing by accident. Scout cannot crawl, log in, or automate LinkedIn or Indeed; those sources are assisted and store only what you paste.</span>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <SectionHead eyebrow="Expand coverage" title="Follow a company" aside={<span className="small muted">Public ATS only</span>} />
        <div className="row wrap">
          <div className="field grow"><label>Company name</label><input value={company} onChange={(e) => setCompany(e.target.value)} placeholder="e.g. JFrog, Forter, Pagaya" /></div>
          <Button variant="primary" onClick={() => follow.mutate()} disabled={!company.trim() || follow.isPending}>{follow.isPending ? "Looking…" : "Find board"}</Button>
        </div>
        <p className="small muted" style={{ marginBottom: 0 }}>Scout checks the company's public Greenhouse or Lever board and schedules it. No LinkedIn scraping.</p>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <SectionHead eyebrow="Assisted search" title="Open a board search" aside={<span className="small muted">The human does the browsing.</span>} />
        <div className="row wrap">
          <div className="field grow"><label>Query</label><input value={query} onChange={(e) => setQuery(e.target.value)} /></div>
          <div className="field"><label>Location</label><input value={location} onChange={(e) => setLocation(e.target.value)} /></div>
        </div>
      </div>

      {sources.isLoading && <Spinner label="Loading sources" />}
      {sources.error && <InlineError error={sources.error} />}
      {groups.map((group) => (
        <section key={group.key} style={{ marginBottom: 24 }}>
          <SectionHead eyebrow={group.eyebrow} title={group.title} aside={<span className="small muted">{group.items.length} sources</span>} />
          <div className="grid two">
            {group.items.map((source) => (
              <div className="card" key={source.id}>
                <div className="between"><div><strong>{source.name}</strong><div className="small muted">{source.adapter} · {source.mode}</div></div><StatePill state={source.health} /></div>
                <div className="row wrap" style={{ margin: "8px 0" }}>
                  <Pill>{source.compliance}</Pill>
                  {source.fetchable && source.enabled && <Pill tone="good">scheduled</Pill>}
                  {source.fetchable && !source.enabled && <Pill tone="warn">not scheduled</Pill>}
                  {!source.fetchable && <Pill tone="warn">assisted</Pill>}
                  {(source.country_codes || []).map((code) => <Pill key={code}>{code}</Pill>)}
                </div>
                <p className="small muted">{source.notes}</p>
                <div className="small faint">last run {relative(source.last_run_at) || "never"}</div>
                <div className="actions" style={{ marginTop: 8 }}>
                  {source.fetchable && !source.enabled && <Button variant="ghost" onClick={() => enable.mutate(source.id)} disabled={enable.isPending}>Enable &amp; schedule</Button>}
                  {source.fetchable && source.enabled && <Button variant="ghost" onClick={() => scan.mutate(source.id)} disabled={scan.isPending}>Run scan</Button>}
                  {!source.fetchable && source.search_url_template && <Button variant="ghost" onClick={() => link.mutate(source.id)}>Open search ↗</Button>}
                </div>
              </div>
            ))}
          </div>
        </section>
      ))}
      {(packs.data?.items || []).map((pack) => (
        <div className="small muted" key={pack.id}>{pack.name}: {pack.notes?.join(" ")}</div>
      ))}
    </>
  );
}
