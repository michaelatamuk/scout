export type Route =
  | { name: "today" }
  | { name: "missions" }
  | { name: "mission"; id: string }
  | { name: "agent" }
  | { name: "run"; id: string }
  | { name: "jobs" }
  | { name: "job"; id: string }
  | { name: "applications" }
  | { name: "application"; id: string }
  | { name: "offers" }
  | { name: "insights" }
  | { name: "profile" }
  | { name: "documents" }
  | { name: "document"; id: string }
  | { name: "interviews" }
  | { name: "interview"; id: string }
  | { name: "sources" }
  | { name: "settings" };

export function parseRoute(hash: string): Route {
  const path = (hash || "#/").replace(/^#/, "").split("?")[0] || "/";
  const parts = path.split("/").filter(Boolean);
  if (parts.length === 0) return { name: "today" };
  const [head, id] = parts;
  switch (head) {
    case "missions": return id ? { name: "mission", id } : { name: "missions" };
    case "agent": return id ? { name: "run", id } : { name: "agent" };
    case "jobs": return id ? { name: "job", id } : { name: "jobs" };
    case "applications": return id ? { name: "application", id } : { name: "applications" };
    case "offers": return { name: "offers" };
    case "insights": return { name: "insights" };
    case "profile": return { name: "profile" };
    case "documents": return id ? { name: "document", id } : { name: "documents" };
    case "interviews": return id ? { name: "interview", id } : { name: "interviews" };
    case "sources": return { name: "sources" };
    case "settings": return { name: "settings" };
    default: return { name: "today" };
  }
}

export function navigate(path: string) {
  window.location.hash = path.startsWith("#") ? path : `#${path}`;
}

export function href(path: string) {
  return `#${path}`;
}
