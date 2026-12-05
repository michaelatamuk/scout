import { useEffect, useState } from "react";
import DOMPurify from "dompurify";
import { marked } from "marked";
import { href, navigate } from "./router";

type IconName =
  | "compass" | "sun" | "route" | "spark" | "briefcase" | "layers" | "user"
  | "file" | "mic" | "plug" | "settings" | "search" | "arrow" | "check"
  | "x" | "alert" | "chevron" | "external" | "plus" | "pause" | "play"
  | "clock" | "star" | "link" | "download" | "upload" | "refresh" | "target" | "moon";

const paths: Record<IconName, string> = {
  compass: "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm4.5 5.5-2.2 6.8-6.8 2.2 2.2-6.8 6.8-2.2Z",
  sun: "M12 4V2m0 20v-2m8-8h2M2 12h2m13.7-5.7 1.4-1.4M4.9 19.1l1.4-1.4m0-11.4L4.9 4.9m14.2 14.2-1.4-1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z",
  route: "M6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4Zm12-10a2 2 0 1 0 0-4 2 2 0 0 0 0 4ZM7 15V9a4 4 0 0 1 4-4h2m-4 10h2a4 4 0 0 1 4 4v1",
  spark: "m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Zm6 11 .9 2.1L21 17l-2.1.9L18 20l-.9-2.1L15 17l2.1-.9L18 14Z",
  briefcase: "M4 8h16v11H4V8Zm4 0V6a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M4 12h16",
  layers: "m12 3 9 5-9 5-9-5 9-5Zm-7 9 7 4 7-4M5 16l7 4 7-4",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm-7 9a7 7 0 0 1 14 0",
  file: "M6 3h8l4 4v14H6V3Zm8 0v5h5M9 13h6M9 17h6",
  mic: "M12 4a3 3 0 0 1 3 3v4a3 3 0 0 1-6 0V7a3 3 0 0 1 3-3Zm-6 7a6 6 0 0 0 12 0M12 17v4m-3 0h6",
  plug: "M9 3v5m6-5v5M7 8h10v4a5 5 0 0 1-10 0V8Zm5 9v4",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1l2-1.6-2-3.4-2.4 1a7.5 7.5 0 0 0-1.7-1L14.8 3h-5.6l-.4 2.6a7.5 7.5 0 0 0-1.7 1l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2l-2 1.6 2 3.4 2.4-1a7.5 7.5 0 0 0 1.7 1l.4 2.6h5.6l.4-2.6a7.5 7.5 0 0 0 1.7-1l2.4 1 2-3.4-2-1.6c.1-.3.1-.7.1-1Z",
  search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16Zm10 3-4.3-4.3",
  arrow: "M5 12h14m-6-6 6 6-6 6",
  check: "m5 12 4 4L19 6",
  x: "M6 6l12 12M18 6 6 18",
  alert: "M12 3 2 21h20L12 3Zm0 6v6m0 3v.1",
  chevron: "m9 6 6 6-6 6",
  external: "M14 4h6v6m0-6-9 9M20 14v6H4V4h6",
  plus: "M12 5v14M5 12h14",
  pause: "M8 5v14M16 5v14",
  play: "m8 5 11 7-11 7V5Z",
  clock: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm0-14v5l3 2",
  star: "m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9L12 3Z",
  link: "M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1.2 1.2M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1.2-1.2",
  download: "M12 3v12m-5-5 5 5 5-5M4 21h16",
  upload: "M12 21V9m-5 5 5-5 5 5M4 3h16",
  refresh: "M20 11a8 8 0 1 0-2.3 6.3M20 4v7h-7",
  target: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Zm0-4a6 6 0 1 0 0-12 6 6 0 0 0 0 12Zm0-4a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
  moon: "M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8Z",
};

export function Icon({ name, size = 18, className = "" }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}

export function Button({
  children, onClick, variant = "primary", type = "button", disabled, title, href: to,
}: {
  children: React.ReactNode;
  onClick?: () => void;
  variant?: "primary" | "ghost" | "quiet" | "danger";
  type?: "button" | "submit";
  disabled?: boolean;
  title?: string;
  href?: string;
}) {
  const className = `btn btn-${variant}`;
  if (to) return <a className={className} href={href(to)} title={title}>{children}</a>;
  return <button className={className} type={type} onClick={onClick} disabled={disabled} title={title}>{children}</button>;
}

export function Pill({ children, tone = "" }: { children: React.ReactNode; tone?: string }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

export function ScoreRing({ score, potential, verdict, size = 64 }: { score: number; potential?: number; verdict?: string; size?: number }) {
  const pct = Math.max(0, Math.min(100, score));
  return (
    <div className={`score-ring ${verdict || ""}`} style={{ width: size, height: size, ["--score" as any]: `${pct * 3.6}deg` }} title={`Ready ${score}${potential !== undefined ? ` · potential ${potential}` : ""}`}>
      <div className="score-inner">
        <strong>{score}</strong>
        {potential !== undefined && potential !== score && <small>/{potential}</small>}
      </div>
    </div>
  );
}

export function Markdown({ text, className = "" }: { text?: string; className?: string }) {
  const html = DOMPurify.sanitize(marked.parse(text || "", { async: false }) as string);
  return <div className={`markdown ${className}`} dangerouslySetInnerHTML={{ __html: html }} />;
}

export function Empty({ title, children, action }: { title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="empty">
      <div className="empty-mark"><Icon name="compass" size={28} /></div>
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

export function SectionHead({ eyebrow, title, aside }: { eyebrow?: string; title: string; aside?: React.ReactNode }) {
  return (
    <div className="section-head">
      <div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h2>{title}</h2></div>
      {aside && <div className="section-aside">{aside}</div>}
    </div>
  );
}

export function StatePill({ state }: { state?: string }) {
  const s = state || "unknown";
  const tone = ["offer", "applied", "screening", "interview", "active", "succeeded", "ok", "done"].includes(s) ? "good"
    : ["rejected", "withdrawn", "failed", "blocked", "cancelled"].includes(s) ? "bad"
    : ["waiting", "approved", "tailoring", "stretch", "pending", "queued"].includes(s) ? "warn"
    : "";
  return <Pill tone={tone}>{s.replace(/_/g, " ")}</Pill>;
}

export function Modal({ open, onClose, title, children, wide }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode; wide?: boolean }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className={`modal ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head"><h2>{title}</h2><button className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="x" /></button></div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
}

export function InlineError({ error }: { error: unknown }) {
  if (!error) return null;
  return <div className="inline-error"><Icon name="alert" size={16} /> <span>{error instanceof Error ? error.message : String(error)}</span></div>;
}

export function Toast({ message, tone = "" }: { message: string; tone?: string }) {
  if (!message) return null;
  return <div className={`toast ${tone}`} role="status">{message}</div>;
}

export function Spinner({ label = "Loading" }: { label?: string }) {
  return <div className="loading"><span className="spinner" /> {label}…</div>;
}

export function useAskScout() {
  const [goal, setGoal] = useState("");
  return { goal, setGoal };
}

export function go(path: string) { navigate(path); }
