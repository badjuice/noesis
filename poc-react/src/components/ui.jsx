// Small shadcn-style building blocks (same look, written by hand for the proof of concept).
import { marked } from "marked";
import DOMPurify from "dompurify";
import { STATUS_LABEL } from "../data.js";

const cx = (...c) => c.filter(Boolean).join(" ");

export function Button({ variant = "primary", size = "md", className, ...props }) {
  const variants = {
    primary: "bg-primary text-primary-fg hover:opacity-90",
    outline: "border border-border bg-card hover:bg-soft",
    ghost: "hover:bg-soft",
  };
  const sizes = { sm: "px-2 py-1 text-xs", md: "px-3 py-1.5 text-sm" };
  return (
    <button
      className={cx("inline-flex items-center gap-1.5 rounded-md font-medium transition disabled:opacity-60 disabled:cursor-not-allowed", variants[variant], sizes[size], className)}
      {...props}
    />
  );
}

export function Card({ className, ...props }) {
  return <section className={cx("rounded-xl border border-border bg-card shadow-sm", className)} {...props} />;
}

export function CardHeader({ title, action, children }) {
  return (
    <header className="flex items-center justify-between border-b border-border px-4 py-3">
      <div>
        <h2 className="font-semibold">{title}</h2>
        {children}
      </div>
      {action}
    </header>
  );
}

export function StatusBadge({ status }) {
  return <span className={cx("badge", `st-${status || "none"}`)}>{STATUS_LABEL[status]}</span>;
}

export function Markdown({ text, className }) {
  const html = DOMPurify.sanitize(marked.parse(text || "", { breaks: true }));
  return <div className={cx("prose-md", className)} dangerouslySetInnerHTML={{ __html: html }} />;
}

export function Star({ on, onClick }) {
  return (
    <button
      type="button"
      title={on ? "Unstar" : "Star"}
      onClick={(e) => { e.stopPropagation(); onClick(); }}
      className={cx("text-lg leading-none", on ? "text-highlight" : "text-muted/40 hover:text-muted")}
    >
      {on ? "★" : "☆"}
    </button>
  );
}

export function SectionTitle({ children }) {
  return <h2 className="text-xs font-semibold uppercase tracking-wide text-muted">{children}</h2>;
}

export const fmt = (d, withYear = false) =>
  d.toLocaleString("en-GB", { day: "2-digit", month: "short", ...(withYear ? { year: "numeric" } : {}), hour: "2-digit", minute: "2-digit" });
