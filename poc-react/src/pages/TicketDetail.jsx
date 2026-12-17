import { useState } from "react";
import { FINAL, STATUSES, COMPUTER_KINDS, code, collaborators, equipment, techName, initials } from "../data.js";
import { Button, Card, CardHeader, Markdown, SectionTitle, Star, StatusBadge, fmt } from "../components/ui.jsx";

const KIND = { desktop: "Desktop", laptop: "Laptop", printer: "Printer", scanner: "Scanner", monitor: "Monitor", network: "Network", phone: "Phone", other: "Other" };
const PRIORITY = { low: "Low", normal: "Normal", high: "High", critical: "Critical" };

export default function TicketDetail({ t, actions }) {
  const closed = FINAL.has(t.status);
  const r = collaborators[t.requester];
  const e = t.equipment && equipment[t.equipment];
  const [pending, setPending] = useState(null); // final status awaiting confirmation

  const choose = (value) => {
    const label = STATUSES.find((s) => s[0] === value)[1];
    if (FINAL.has(value)) setPending({ value, label });
    else actions.setStatus(t.number, value, label);
  };

  return (
    <>
      <a href="#/tickets" className="text-sm text-link hover:underline">← Help desk</a>
      <div className="mt-2 flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 text-sm text-muted">
            <span className="font-mono">{code(t.number)}</span> · <span>Ficha n.º {t.number}</span>
            <Star on={t.starred} onClick={() => actions.toggleStar(t.number)} />
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">{t.title}</h1>
        </div>
        <StatusBadge status={t.status} />
      </div>

      {closed && (
        <div className="mt-4 rounded-lg border border-border bg-soft px-4 py-3 text-sm">
          🔒 Closed {fmt(t.closedAt, true)}. This record is read-only. Any further work goes in a new ticket linked to {code(t.number)}.
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-5">
        <div className="space-y-4 lg:col-span-3">
          <Card className="p-4">
            <SectionTitle>1 · Request</SectionTitle>
            <Fields rows={[["Opened", fmt(t.openedAt, true)], ["Priority", <span className={`prio-${t.priority}`}>{PRIORITY[t.priority]}</span>], ["Category", t.category], ["Assignee", techName(t.assignee) || "Unassigned"]]} />
          </Card>
          <Card className="p-4">
            <SectionTitle>2 · Requester</SectionTitle>
            <div className="mt-3 text-sm">
              <div className="font-medium">{r.name}</div>
              <div className="text-muted">{r.role} · {r.department} · ext. {r.extension}</div>
              <div className="text-link">{r.email}</div>
            </div>
          </Card>
          <Card className="p-4">
            <SectionTitle>3 · Equipment</SectionTitle>
            {e ? (
              <Fields rows={[
                ["Type", KIND[e.kind]],
                ["Brand / model", `${e.brand} ${e.model}`],
                ["N.º Património", <span className="font-mono">{e.asset}</span>],
                ["Serial", <span className="font-mono">{e.serial}</span>],
                // Operating system only for desktops and laptops (SPEC §3).
                ...(COMPUTER_KINDS.has(e.kind) ? [["Operating system", e.os || "—"]] : []),
                ["Location", e.location],
              ]} />
            ) : <p className="mt-3 text-sm text-muted">No equipment linked.</p>}
          </Card>
          <Card className="p-4">
            <SectionTitle>4 · Reason</SectionTitle>
            <Markdown text={t.description} className="mt-3 text-sm" />
          </Card>
          <Card className="p-4">
            <SectionTitle>5 · Result of the intervention</SectionTitle>
            <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
              <span className="text-muted">Result</span>
              {closed ? <StatusBadge status={t.status} /> : (
                <select value={t.status} onChange={(ev) => choose(ev.target.value)} className="rounded-md border border-border bg-card px-2 py-1.5">
                  <option value="" disabled>Choose…</option>
                  <optgroup label="Keeps the ticket open">
                    {STATUSES.filter(([k]) => !FINAL.has(k)).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
                  </optgroup>
                  <optgroup label="Final: closes the ticket">
                    {STATUSES.filter(([k]) => FINAL.has(k)).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
                  </optgroup>
                </select>
              )}
            </div>
            {t.observations && <p className="mt-3 text-sm"><span className="text-muted">Observations:</span> {t.observations}</p>}
          </Card>
          <section className="rounded-xl border border-dashed border-border bg-card p-4">
            <SectionTitle>6 · Signatures</SectionTitle>
            <p className="mt-2 text-sm text-muted">Print the form, sign on paper, then attach the scan. (Not in this proof of concept.)</p>
            <div className="mt-3 flex gap-2">
              <Button variant="outline" disabled>🖨 Print form</Button>
              <Button variant="outline" disabled>📎 Attach signed scan</Button>
            </div>
          </section>
        </div>

        <div className="lg:col-span-2">
          <Card>
            <CardHeader title="Work log"><p className="text-xs text-muted">What was done, step by step. Markdown supported.</p></CardHeader>
            {!closed && <LogForm onAdd={(text, minutes) => actions.addLog(t.number, text, minutes)} />}
            <ol className="divide-y divide-border">
              {t.log.map((x) => (
                <li key={x.id} className={`flex gap-3 px-4 py-3 ${x.statusChange ? "bg-soft/60" : ""}`}>
                  <div className={`grid h-7 w-7 shrink-0 place-items-center rounded-full text-[11px] font-bold ${x.statusChange ? "bg-highlight text-[#1d1d1d]" : "bg-primary text-primary-fg"}`}>
                    {initials(techName(x.author))}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-baseline gap-x-2 text-xs text-muted">
                      <span className="font-medium text-fg">{techName(x.author)}</span>
                      <span>{fmt(x.at)}</span>
                      {x.minutes && <span>· {x.minutes} min</span>}
                    </div>
                    <Markdown text={x.text} className="text-sm" />
                  </div>
                </li>
              ))}
            </ol>
          </Card>
        </div>
      </div>

      {pending && (
        <div className="fixed inset-0 z-40 grid place-items-center bg-black/40 p-4" onClick={() => setPending(null)}>
          <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-xl border border-border bg-card p-5 shadow-xl" onClick={(ev) => ev.stopPropagation()}>
            <h3 className="text-lg font-semibold">Close {code(t.number)}?</h3>
            <p className="mt-2 text-sm text-muted">
              <b className="text-fg">{pending.label}</b> is a final result. The ticket becomes read-only; later work goes in a new linked ticket.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setPending(null)}>Cancel</Button>
              <Button onClick={() => { actions.setStatus(t.number, pending.value, pending.label); setPending(null); }}>Close ticket</Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

function Fields({ rows }) {
  return (
    <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
      {rows.map(([k, v]) => [<dt key={`${k}-k`} className="text-muted">{k}</dt>, <dd key={`${k}-v`}>{v}</dd>])}
    </dl>
  );
}

function LogForm({ onAdd }) {
  const [text, setText] = useState("");
  const [minutes, setMinutes] = useState("");
  const [tab, setTab] = useState("write");
  const submit = (ev) => {
    ev.preventDefault();
    if (!text.trim()) return;
    onAdd(text.trim(), minutes ? Number(minutes) : null);
    setText(""); setMinutes(""); setTab("write");
  };
  return (
    <form onSubmit={submit} className="space-y-2 border-b border-border p-4">
      <div className="flex gap-1 text-xs">
        {["write", "preview"].map((k) => (
          <button key={k} type="button" onClick={() => setTab(k)} className={`rounded px-2 py-1 capitalize ${tab === k ? "bg-soft font-semibold" : ""}`}>{k}</button>
        ))}
      </div>
      {tab === "write" ? (
        <textarea value={text} onChange={(ev) => setText(ev.target.value)} rows={4} placeholder="e.g. Installed Windows 11 and Office 2021"
                  className="w-full rounded-md border border-border bg-bg p-2 font-mono text-sm outline-none focus:ring-2 focus:ring-primary/40" />
      ) : (
        <div className="min-h-[6.5rem] rounded-md border border-border bg-bg p-2 text-sm">
          {text ? <Markdown text={text} /> : <p className="text-muted">Nothing to preview.</p>}
        </div>
      )}
      <div className="flex items-center gap-2">
        <input value={minutes} onChange={(ev) => setMinutes(ev.target.value)} type="number" min="0" placeholder="min"
               className="w-20 rounded-md border border-border bg-bg px-2 py-1.5 text-sm" />
        <span className="text-xs text-muted">time spent</span>
        <Button className="ml-auto" disabled={!text.trim()}>Add entry</Button>
      </div>
    </form>
  );
}
