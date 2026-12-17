import { FINAL, me, code } from "../data.js";
import { Card, CardHeader, StatusBadge, fmt } from "../components/ui.jsx";

export default function Dashboard({ tickets, go }) {
  const open = tickets.filter((t) => !FINAL.has(t.status));
  const closed = tickets.filter((t) => FINAL.has(t.status) && t.closedAt);
  const avg = closed.length ? closed.reduce((s, t) => s + (t.closedAt - t.openedAt) / 3600e3, 0) / closed.length : 0;
  const stats = [
    ["Open tickets", open.length, "open"],
    ["Unassigned", open.filter((t) => !t.assignee).length, "unassigned"],
    ["Awaiting part", open.filter((t) => t.status === "awaiting_part").length, "open"],
    ["Avg. time to close", `${avg.toFixed(1)} h`, "closed"],
  ];
  const mine = open.filter((t) => t.assignee === me.id);
  const recent = tickets
    .flatMap((t) => t.log.map((e) => ({ ...e, ticket: t })))
    .sort((a, b) => b.at - a.at)
    .slice(0, 6);

  return (
    <>
      <h1 className="text-2xl font-bold tracking-tight">Good to see you, {me.name.split(" ")[0]}</h1>
      <p className="mt-1 text-sm text-muted">Here's where things stand today.</p>

      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {stats.map(([label, value, f]) => (
          <button key={label} onClick={() => go(`/tickets?f=${f}`)}
                  className="rounded-xl border border-border bg-card p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow">
            <div className="text-xs font-medium uppercase tracking-wide text-muted">{label}</div>
            <div className="mt-2 text-3xl font-bold text-link">{value}</div>
          </button>
        ))}
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="My open tickets" action={<a href="#/tickets?f=mine" className="text-sm text-link hover:underline">See all</a>} />
          <ul className="divide-y divide-border">
            {mine.map((t) => (
              <li key={t.number}>
                <a href={`#/tickets/${t.number}`} className="flex items-center gap-3 px-4 py-3 hover:bg-soft">
                  <span className="font-mono text-xs text-muted">{code(t.number)}</span>
                  <span className="flex-1 truncate text-sm font-medium">{t.title}</span>
                  <StatusBadge status={t.status} />
                </a>
              </li>
            ))}
            {!mine.length && <li className="px-4 py-6 text-sm text-muted">Nothing open. Nice.</li>}
          </ul>
        </Card>

        <Card>
          <CardHeader title="Reminders" />
          <div className="space-y-2 p-4 text-sm">
            <div className="rounded-lg border-l-4 border-highlight bg-soft p-3">
              <div className="text-xs text-muted">Monday · 08:30</div>
              SSD should arrive. Finish <a className="text-link underline" href="#/tickets/3">#T-0003</a>.
            </div>
            <p className="text-xs text-muted">Reminders are a v0.2 feature; this one is static.</p>
          </div>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader title="Recent work" />
        <ul className="divide-y divide-border text-sm">
          {recent.map((e) => (
            <li key={e.id} className="flex gap-3 px-4 py-2.5">
              <span className="w-28 shrink-0 text-xs text-muted">{fmt(e.at)}</span>
              <a href={`#/tickets/${e.ticket.number}`} className="font-mono text-xs text-link">{code(e.ticket.number)}</a>
              <span className="truncate">{e.text.replace(/[*`]/g, "")}</span>
            </li>
          ))}
        </ul>
      </Card>
    </>
  );
}
