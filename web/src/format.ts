export function money(value?: number | null, currency = "", period = "") {
  if (value === null || value === undefined) return "";
  const formatted = new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(value);
  const suffix = period ? `/${period}` : "";
  return `${formatted} ${currency}${suffix}`.trim();
}

export function salary(s?: { min?: number; max?: number; currency?: string; period?: string } | null) {
  if (!s || (s.min === undefined && s.max === undefined)) return "Salary not stated";
  if (s.min && s.max) return `${money(s.min, s.currency, s.period)} – ${money(s.max, s.currency, s.period)}`;
  return money(s.min ?? s.max, s.currency, s.period);
}

export function relative(value?: string | null) {
  if (!value) return "";
  const then = new Date(value).getTime();
  if (Number.isNaN(then)) return value;
  const days = Math.round((Date.now() - then) / 86400000);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 30) return `${days}d ago`;
  return new Date(value).toLocaleDateString();
}

export function date(value?: string | null) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export function time(value?: string | null) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function titleCase(value?: string) {
  return (value || "").replace(/[_-]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function initials(value?: string) {
  return (value || "?").split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase() || "").join("");
}

export function verdictClass(verdict?: string) {
  if (verdict === "strong") return "good";
  if (verdict === "good") return "ok";
  if (verdict === "stretch") return "warn";
  if (verdict === "blocked" || verdict === "poor") return "bad";
  return "";
}
