import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "./api";
import { Icon, Toast } from "./components";
import { href, navigate, parseRoute } from "./router";
import type { Route } from "./router";
import type { OnboardingStatus, Today } from "./types";
import { OnboardingView } from "./views/Onboarding";
import { TodayView } from "./views/Today";
import { MissionsView, MissionView } from "./views/Missions";
import { AgentView, RunView } from "./views/Agent";
import { JobsView, JobView } from "./views/Jobs";
import { ApplicationsView, ApplicationView } from "./views/Applications";
import { OffersView } from "./views/Offers";
import { InsightsView } from "./views/Insights";
import { ProfileView } from "./views/Profile";
import { DocumentsView, DocumentView } from "./views/Documents";
import { InterviewsView, InterviewView } from "./views/Interviews";
import { SourcesView } from "./views/Sources";
import { SettingsView } from "./views/Settings";

const NAV = [
  { path: "/", label: "Today", icon: "sun" as const },
  { path: "/missions", label: "Missions", icon: "route" as const },
  { path: "/agent", label: "Agent", icon: "spark" as const },
  { path: "/jobs", label: "Jobs", icon: "briefcase" as const },
  { path: "/applications", label: "Applications", icon: "layers" as const },
  { path: "/offers", label: "Offers", icon: "star" as const },
  { path: "/insights", label: "Insights", icon: "target" as const },
  { path: "/profile", label: "Profile", icon: "user" as const },
  { path: "/documents", label: "Documents", icon: "file" as const },
  { path: "/interviews", label: "Interviews", icon: "mic" as const },
  { path: "/sources", label: "Sources", icon: "plug" as const },
];

function navActive(route: Route, path: string) {
  if (path === "/") return route.name === "today";
  return route.name.includes(path.slice(1).split("/")[0]) || (path === "/agent" && route.name === "run") || (path === "/missions" && route.name === "mission");
}

export default function App() {
  const [route, setRoute] = useState<Route>(parseRoute(window.location.hash));
  const [theme, setTheme] = useState(localStorage.getItem("scout-theme") || "light");
  const [goal, setGoal] = useState("");
  const [toast, setToast] = useState("");
  const queryClient = useQueryClient();

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("scout-theme", theme);
  }, [theme]);

  useEffect(() => {
    const page = crumb(route);
    document.title = page === "Today" ? "Scout — a private career operator" : `${page} · Scout`;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "dark" ? "#111612" : "#f6f3ea");
  }, [route, theme]);

  useEffect(() => {
    const onChange = () => { setRoute(parseRoute(window.location.hash)); window.scrollTo({ top: 0 }); };
    window.addEventListener("hashchange", onChange);
    if (!window.location.hash) window.location.hash = "#/";
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const today = useQuery<Today>({ queryKey: ["today"], queryFn: () => api.get<Today>("/api/today"), refetchInterval: 30000 });
  const health = useQuery<any>({ queryKey: ["health"], queryFn: () => api.get("/api/health"), refetchInterval: 30000 });
  const onboarding = useQuery<OnboardingStatus>({ queryKey: ["onboarding"], queryFn: () => api.get("/api/onboarding"), refetchInterval: 30000 });

  const ask = useMutation({
    mutationFn: (text: string) => api.post<{ run: any }>("/api/agent/chat", { kind: "chat", goal: text }),
    onSuccess: (data) => {
      setGoal("");
      queryClient.invalidateQueries({ queryKey: ["runs"] });
      navigate(`/agent/${data.run.id}`);
    },
    onError: (error) => setToast(errorMessage(error)),
  });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (goal.trim().length < 3) return;
    ask.mutate(goal.trim());
  };

  const counts = {
    approvals: today.data?.approvals?.length || 0,
    missions: today.data?.missions?.filter((m) => m.status === "active").length || 0,
    jobs: today.data?.missions?.reduce((sum, m) => sum + (m.step_counts?.pending || 0), 0) || 0,
  };

  const serverCounts = health.data?.counts || {};
  const visibleNav = NAV.filter((item) => {
    if (item.path === "/applications") return (serverCounts.applications || 0) > 0 || route.name.includes("application");
    if (item.path === "/documents") return (serverCounts.documents || 0) > 0 || route.name.includes("document");
    if (item.path === "/interviews") return (serverCounts.interviews || 0) > 0 || route.name.includes("interview");
    return true;
  });

  if (onboarding.data?.needed && route.name !== "settings") {
    return <OnboardingView status={onboarding.data} />;
  }

  return (
    <div className="app">
      <aside className="rail">
        <a className="brand" href={href("/")} aria-label="Scout home">
          <img className="brand-mark" src="/icon.svg" alt="" width={38} height={38} />
          <span className="brand-copy"><strong>Scout</strong><span>private career operator</span></span>
        </a>
        <nav className="nav" aria-label="Primary">
          {visibleNav.map((item) => (
            <a key={item.path} href={href(item.path)} className={`nav-item ${navActive(route, item.path) ? "active" : ""}`}>
              <Icon name={item.icon} size={17} />
              <span>{item.label}</span>
              {item.label === "Missions" && counts.missions > 0 && <span className="count">{counts.missions}</span>}
              {item.label === "Today" && counts.approvals > 0 && <span className="count">{counts.approvals}</span>}
            </a>
          ))}
        </nav>
        <div className="rail-label">Control</div>
        <nav className="nav">
          <a className={`nav-item ${navActive(route, "/settings") ? "active" : ""}`} href={href("/settings")}>
            <Icon name="settings" size={17} /><span>Settings</span>
          </a>
        </nav>
        <div className="rail-foot">
          <div className="agent-pill">
            <span className={`dot ${health.data?.ai?.provider && health.data?.ai?.provider !== "rules" ? "good" : "warn"}`} />
            <span>{health.data?.ai?.model || "agent offline"}</span>
          </div>
          <div className="agent-pill">
            <span className="dot good" />
            <span>local · {health.data?.coverage?.percent ?? "—"}% agent-owned</span>
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div className="crumb">{crumb(route)}</div>
          <div className="top-search">
            <form className="ask-form" onSubmit={submit}>
              <input className="ask-input" value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="Ask Scout to find, explain, tailor…" aria-label="Ask Scout" />
              <button className="top-icon" type="submit" aria-label="Send goal" disabled={ask.isPending}><Icon name="arrow" /></button>
            </form>
            <button className="top-icon" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label="Toggle theme">
              <Icon name={theme === "dark" ? "sun" : "moon"} />
            </button>
          </div>
        </header>

        <div className="page">
          {route.name === "today" && <TodayView today={today.data} loading={today.isLoading} error={today.error} />}
          {route.name === "missions" && <MissionsView />}
          {route.name === "mission" && <MissionView id={route.id} />}
          {route.name === "agent" && <AgentView />}
          {route.name === "run" && <RunView id={route.id} />}
          {route.name === "jobs" && <JobsView />}
          {route.name === "job" && <JobView id={route.id} />}
          {route.name === "applications" && <ApplicationsView />}
          {route.name === "application" && <ApplicationView id={route.id} />}
          {route.name === "offers" && <OffersView />}
          {route.name === "insights" && <InsightsView />}
          {route.name === "profile" && <ProfileView />}
          {route.name === "documents" && <DocumentsView />}
          {route.name === "document" && <DocumentView id={route.id} />}
          {route.name === "interviews" && <InterviewsView />}
          {route.name === "interview" && <InterviewView id={route.id} />}
          {route.name === "sources" && <SourcesView />}
          {route.name === "settings" && <SettingsView />}
        </div>
        <Toast message={toast} />
      </main>
    </div>
  );
}

function crumb(route: Route) {
  if (route.name === "today") return "Today";
  if (route.name === "missions" || route.name === "mission") return "Missions";
  if (route.name === "agent" || route.name === "run") return "Agent";
  if (route.name === "jobs" || route.name === "job") return "Jobs";
  if (route.name === "applications" || route.name === "application") return "Applications";
  if (route.name === "offers") return "Offers";
  if (route.name === "insights") return "Insights";
  if (route.name === "profile") return "Profile";
  if (route.name === "documents" || route.name === "document") return "Documents";
  if (route.name === "interviews" || route.name === "interview") return "Interviews";
  if (route.name === "sources") return "Sources";
  return "Settings";
}
