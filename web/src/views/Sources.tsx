import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, Empty, Icon, InlineError, Pill, SectionHead, Spinner, StatePill } from "../components";
import { relative, titleCase } from "../format";
import type { Source } from "../types";

export function SourcesView() {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("backend engineer");
  const [location, setLocation] = useState("Tel Aviv");
  const [notice, setNotice] = useState("");
  const sources = useQuery<{ items: Source[] }>({ queryKey: ["sources"], queryFn: () => api.get("/api/sources") });
  const packs = useQuery<{ items: any[] }>({ queryKey: ["packs"], queryFn: () => api.get("/api/sources/packs") });
  const scan = useMutation({
    mutationFn: (id: string) => api.post(`/api/sources/${id}/scan`),
    onSuccess: () => { setNotice("Scan finished"); queryClient.invalidateQueries(); },
  });
  const link = useMutation({
    mutationFn: (id: string) => api.post<{ url: string }>(`/api/sources/${id}/search-link`, { query, location }),
    onSuccess: (data) => { setNotice("Search link ready. It opens in a new tab; Scout does not crawl it."); window.open(data.url, "_blank"); },
  });
  const items = sources.data?.items || [];
  const grouped = Object.fromEntries(Array.from(new Set(items.map((s) => s.pack))).map((pack) => [pack, items.filter((s) => s.pack === pack)]));
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Coverage, not crawling</div>
          <h1>Sources</h1>
          <p>Official APIs and RSS are fetched politely. Assisted boards open a search; Scout never crawls LinkedIn, Indeed, or restricted boards.</p>
        </div>
        <Button variant="ghost" href="/agent"><Icon name="spark" size={16} /> Ask Scout to repair coverage</Button>
      </div>
      {notice && <div className="card soft" style={{ marginBottom: 12 }}><span className="small">{notice}</span></div>}
      <InlineError error={scan.error || link.error} />
      <div className="card" style={{ marginBottom: 16 }}>
        <SectionHead eyebrow="Assisted search" title="Open a board search" aside={<span className="small muted">The human does the browsing.</span>} />
        <div className="row wrap">
          <div className="field grow"><label>Query</label><input value={query} onChange={(e) => setQuery(e.target.value)} /></div>
          <div className="field"><label>Location</label><input value={location} onChange={(e) => setLocation(e.target.value)} /></div>
        </div>
      </div>

      {sources.isLoading && <Spinner label="Loading sources" />}
      {sources.error && <InlineError error={sources.error} />}
      {Object.entries(grouped).map(([pack, packSources]) => (
        <section key={pack} style={{ marginBottom: 24 }}>
          <SectionHead eyebrow={`${pack.toUpperCase()} pack`} title={pack === "il" ? "Israel" : titleCase(pack)} aside={<span className="small muted">{packSources.length} sources</span>} />
          <div className="grid two">
            {packSources.map((source) => (
              <div className="card" key={source.id}>
                <div className="between"><div><strong>{source.name}</strong><div className="small muted">{source.adapter} · {source.mode}</div></div><StatePill state={source.health} /></div>
                <div className="row wrap" style={{ margin: "8px 0" }}>
                  <Pill>{source.compliance}</Pill>
                  {source.fetchable && source.enabled && <Pill tone="good">scheduled</Pill>}
                  {!source.fetchable && <Pill tone="warn">assisted</Pill>}
                  {(source.country_codes || []).map((code) => <Pill key={code}>{code}</Pill>)}
                </div>
                <p className="small muted">{source.notes}</p>
                <div className="small faint">last run {relative(source.last_run_at) || "never"}</div>
                <div className="actions" style={{ marginTop: 8 }}>
                  {source.fetchable && <Button variant="ghost" onClick={() => scan.mutate(source.id)} disabled={scan.isPending}>Run scan</Button>}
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
