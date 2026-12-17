import { useState } from "react";
import { FINAL, me, code, collaborators, techName } from "../data.js";
import { Star, StatusBadge } from "../components/ui.jsx";

const FILTERS = [
  ["all", "All", () => true],
  ["mine", "Mine", (t) => t.assignee === me.id],
  ["assigned", "Assigned", (t) => t.assignee != null],
  ["unassigned", "Unassigned", (t) => t.assignee == null],
  ["starred", "Starred", (t) => t.starred],
  ["open", "Open", (t) => !FINAL.has(t.status)],
  ["closed", "Closed", (t) => FINAL.has(t.status)],
];
const PRIORITY = { low: "Low", normal: "Normal", high: "High", critical: "Critical" };

function matches(t, q) {
  if (!q) return true;
  const s = q.trim().toLowerCase();
  const num = s.replace(/^#?t-?/, "").replace(/^0+/, "");
  return t.title.toLowerCase().includes(s) || collaborators[t.requester].name.toLowerCase().includes(s) || (num && /^\d+$/.test(num) && t.number === Number(num));
}

export default function TicketList({ tickets, filter, q: initialQ, go, actions }) {
  // Filtering happens in the browser, so it's instant and chips can show live counts.
  const [q, setQ] = useState(initialQ);
  const searched = tickets.filter((t) => matches(t, q));
  const active = FILTERS.find((f) => f[0] === filter) || FILTERS[0];
  const rows = searched.filter(active[2]).sort((a, b) => b.number - a.number);

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Help desk</h1>
          <p className="mt-1 text-sm text-muted">Filtering runs in the browser: instant, with live counts on each filter.</p>
        </div>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by code, title or requester"
               className="w-full max-w-xs rounded-md border border-border bg-card px-3 py-1.5 text-sm outline-none focus:ring-2 focus:ring-primary/40" />
      </div>

      <div className="mt-4 flex flex-wrap gap-1.5">
        {FILTERS.map(([key, label, fn]) => {
          const on = key === active[0];
          return (
            <button key={key} onClick={() => go(`/tickets?f=${key}${q ? `&q=${encodeURIComponent(q)}` : ""}`)}
                    className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm ${on ? "border-primary bg-primary text-primary-fg" : "border-border bg-card hover:bg-soft"}`}>
              {label}
              <span className={`rounded-full px-1.5 text-[11px] ${on ? "bg-white/20" : "bg-soft text-muted"}`}>{searched.filter(fn).length}</span>
            </button>
          );
        })}
      </div>

      <div className="mt-4 overflow-x-auto rounded-xl border border-border bg-card shadow-sm">
        <table className="w-full text-sm">
          <thead className="border-b border-border text-left text-xs uppercase tracking-wide text-muted">
            <tr>
              <th className="w-8 px-3 py-2" />
              <th className="px-3 py-2">Code</th>
              <th className="px-3 py-2">Title</th>
              <th className="hidden px-3 py-2 md:table-cell">Requester</th>
              <th className="hidden px-3 py-2 lg:table-cell">Assignee</th>
              <th className="px-3 py-2">Priority</th>
              <th className="px-3 py-2">Result</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {rows.map((t) => {
              const r = collaborators[t.requester];
              return (
                <tr key={t.number} className="cursor-pointer hover:bg-soft" onClick={() => go(`/tickets/${t.number}`)}>
                  <td className="px-3 py-2.5 text-center"><Star on={t.starred} onClick={() => actions.toggleStar(t.number)} /></td>
                  <td className="whitespace-nowrap px-3 py-2.5 font-mono text-xs text-muted">{code(t.number)}</td>
                  <td className="px-3 py-2.5 font-medium">{t.title}</td>
                  <td className="hidden px-3 py-2.5 md:table-cell">{r.name}<div className="text-xs text-muted">{r.department}</div></td>
                  <td className="hidden px-3 py-2.5 lg:table-cell">{t.assignee ? techName(t.assignee) : <span className="italic text-muted">Unassigned</span>}</td>
                  <td className={`px-3 py-2.5 prio-${t.priority}`}>{PRIORITY[t.priority]}</td>
                  <td className="px-3 py-2.5"><StatusBadge status={t.status} /></td>
                </tr>
              );
            })}
            {!rows.length && <tr><td colSpan={7} className="px-3 py-10 text-center text-muted">No tickets match this filter.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
