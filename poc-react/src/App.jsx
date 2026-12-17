import { useEffect, useState } from "react";
import { initialTickets, me, initials, FINAL } from "./data.js";
import { Button } from "./components/ui.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import TicketList from "./pages/TicketList.jsx";
import TicketDetail from "./pages/TicketDetail.jsx";

const NAV = [
  { key: "dashboard", label: "Dashboard", icon: "M3 10.5 12 3l9 7.5V21h-6v-6H9v6H3z" },
  { key: null, label: "Overview", icon: "M4 20V10M10 20V4M16 20v-7M22 20H2" },
  { key: "tickets", label: "Help desk", icon: "M3 7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v3a2 2 0 0 0 0 4v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-3a2 2 0 0 0 0-4z" },
  { key: null, label: "Knowledge base", icon: "M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5zM4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5" },
  { key: null, label: "Contacts", icon: "M9 4.5a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7M2 21c0-3.9 3.1-7 7-7s7 3.1 7 7" },
  { key: null, label: "Inventory", icon: "M21 8 12 3 3 8v8l9 5 9-5zM3 8l9 5 9-5M12 13v8" },
];

const save = (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } };

export default function App() {
  const [tickets, setTickets] = useState(initialTickets);
  // Minimal hash routing: #/ , #/tickets?f=open , #/tickets/3
  const [route, setRoute] = useState(location.hash.slice(1) || "/");
  const [theme, setTheme] = useState(document.documentElement.dataset.theme);
  const [dark, setDark] = useState(document.documentElement.classList.contains("dark"));
  const [toast, setToast] = useState(null);

  useEffect(() => {
    const onHash = () => setRoute(location.hash.slice(1) || "/");
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);
  useEffect(() => { document.documentElement.dataset.theme = theme; save("noesis-theme", theme); }, [theme]);
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); save("noesis-dark", dark ? "1" : "0"); }, [dark]);
  useEffect(() => { if (!toast) return; const id = setTimeout(() => setToast(null), 2500); return () => clearTimeout(id); }, [toast]);

  const go = (path) => { location.hash = path; };
  const update = (number, fn) => setTickets((ts) => ts.map((t) => (t.number === number ? fn(t) : t)));

  const actions = {
    toggleStar: (n) => update(n, (t) => ({ ...t, starred: !t.starred })),
    addLog: (n, text, minutes) => {
      update(n, (t) => ({ ...t, log: [{ id: crypto.randomUUID(), author: me.id, text, at: new Date(), minutes, statusChange: false }, ...t.log] }));
      setToast("Entry added");
    },
    setStatus: (n, status, label) => {
      update(n, (t) => ({
        ...t,
        status,
        closedAt: FINAL.has(status) ? new Date() : null,
        log: [{ id: crypto.randomUUID(), author: me.id, text: `Status → **${label}**`, at: new Date(), statusChange: true }, ...t.log],
      }));
      setToast(FINAL.has(status) ? "Ticket closed" : `Status: ${label}`);
    },
  };

  const [path, query] = route.split("?");
  const params = new URLSearchParams(query);
  const detail = path.match(/^\/tickets\/(\d+)/);
  const section = path.startsWith("/tickets") ? "tickets" : "dashboard";

  let page;
  if (detail) {
    const t = tickets.find((x) => x.number === Number(detail[1]));
    page = t ? <TicketDetail t={t} actions={actions} go={go} /> : <p>Ticket not found.</p>;
  } else if (section === "tickets") {
    page = <TicketList key={params.get("q") || ""} tickets={tickets} filter={params.get("f") || "all"} q={params.get("q") || ""} go={go} actions={actions} />;
  } else {
    page = <Dashboard tickets={tickets} go={go} />;
  }

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 flex-col bg-side text-side-fg md:flex">
        <div className="h-1" style={{ background: "var(--stripe)" }} />
        <div className="px-5 py-5">
          <div className="text-xl font-bold tracking-tight">Noesis</div>
          <div className="text-xs text-side-muted">Help desk · Gabinete de Informática</div>
        </div>
        <nav className="flex-1 space-y-0.5 px-3 text-sm">
          {NAV.map((n) =>
            n.key ? (
              <a key={n.label} href={n.key === "tickets" ? "#/tickets" : "#/"}
                 className={`relative flex items-center gap-3 rounded-md px-3 py-2 hover:bg-side-active ${section === n.key ? "bg-side-active font-semibold" : ""}`}>
                {section === n.key && <span className="absolute bottom-2 left-0 top-2 w-1 rounded-r bg-side-mark" />}
                <Icon d={n.icon} /> {n.label}
              </a>
            ) : (
              <span key={n.label} title="Later phase" className="flex cursor-default items-center gap-3 rounded-md px-3 py-2 text-side-muted">
                <Icon d={n.icon} /> {n.label}
                <span className="ml-auto rounded bg-white/10 px-1.5 text-[10px] uppercase tracking-wide">soon</span>
              </span>
            ),
          )}
        </nav>
        <div className="px-5 pb-2 text-[11px] text-side-muted">v0.1.0-poc</div>
        <div className="flex items-center gap-3 border-t border-white/10 px-4 py-4">
          <div className="grid h-9 w-9 place-items-center rounded-full bg-side-mark text-sm font-bold text-[#1d1d1d]">{initials(me.name)}</div>
          <div className="min-w-0 text-sm">
            <div className="truncate font-medium">{me.name}</div>
            <div className="truncate text-xs text-side-muted">{me.email}</div>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-14 items-center gap-3 border-b border-border bg-card/90 px-4 backdrop-blur md:px-6">
          <form className="max-w-md flex-1" onSubmit={(e) => { e.preventDefault(); go(`/tickets?q=${encodeURIComponent(e.target.q.value)}`); }}>
            <input name="q" placeholder="Search tickets, e.g. T-0003 or a name…"
                   className="w-full rounded-md border border-border bg-bg px-3 py-1.5 text-sm outline-none focus:ring-2 focus:ring-primary/40" />
          </form>
          <div className="ml-auto flex items-center gap-2">
            <div className="hidden rounded-md border border-border p-0.5 text-xs sm:flex" role="group" aria-label="Color theme">
              {["flag", "logo"].map((k) => (
                <button key={k} type="button" onClick={() => setTheme(k)}
                        className={`rounded px-2 py-1 capitalize ${theme === k ? "bg-primary text-primary-fg" : ""}`}>{k}</button>
              ))}
            </div>
            <Button variant="outline" size="sm" title="Toggle dark mode" onClick={() => setDark((d) => !d)}>◐</Button>
            <Button variant="outline" size="sm" title="Notifications (later)" className="relative">
              🔔<span className="absolute -right-1 -top-1 h-2 w-2 rounded-full bg-accent" />
            </Button>
            <Button disabled title="Not in this proof of concept">+ New ticket</Button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 md:px-6">{page}</main>
      </div>

      {toast && (
        <div className="fixed bottom-4 right-4 z-50 rounded-lg border border-border bg-card px-4 py-2.5 text-sm shadow-lg">{toast}</div>
      )}
    </div>
  );
}

function Icon({ d }) {
  return (
    <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  );
}
