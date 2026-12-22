// The Markdown view of the big text fields: the text as it will look, and typed in directly.
// Marks (#, **, - [ ], ```…) are hidden and the result shown, except on the line the cursor is on,
// where they come back so they can be changed. Checkboxes can be ticked with a click.
// Built by esbuild into static/build/live-editor.js (npm run build); static/js/app.js loads it.
import { EditorState, Prec } from "@codemirror/state";
import { Decoration, EditorView, ViewPlugin, WidgetType, keymap, placeholder as placeholderText } from "@codemirror/view";
import { defaultKeymap, history, historyKeymap } from "@codemirror/commands";
import { Language, languageDataProp, syntaxTree } from "@codemirror/language";
import { deleteMarkupBackward, insertNewlineContinueMarkup, markdownLanguage } from "@codemirror/lang-markdown";
import { GFM, parser } from "@lezer/markdown";

const MENTION = /(^|[^\w/[])(#T-\d{4,})\b/g;
const REF_URL = /^\/(tickets|kb)\/\d+\/$/;
const SAFE_IMG = /^(\/files\/|https?:\/\/)/;

class Bullet extends WidgetType {
  eq() { return true; }
  toDOM() {
    const s = document.createElement("span");
    s.className = "cm-md-bullet";
    s.textContent = "•";
    return s;
  }
}

class TaskBox extends WidgetType {
  constructor(done) { super(); this.done = done; }
  eq(o) { return o.done === this.done; }
  toDOM() {
    const s = document.createElement("span");
    s.className = "cm-md-task-box" + (this.done ? " is-done" : "");
    s.setAttribute("role", "checkbox");
    s.setAttribute("aria-checked", this.done ? "true" : "false");
    return s;
  }
  ignoreEvent() { return false; }
}

class Rule extends WidgetType {
  eq() { return true; }
  toDOM() {
    const s = document.createElement("span");
    s.className = "cm-md-hr";
    return s;
  }
}

class Picture extends WidgetType {
  constructor(src, alt) { super(); this.src = src; this.alt = alt; }
  eq(o) { return o.src === this.src && o.alt === this.alt; }
  toDOM() {
    const img = document.createElement("img");
    img.className = "cm-md-img";
    img.src = this.src;
    img.alt = this.alt;
    img.loading = "lazy";
    return img;
  }
  ignoreEvent() { return false; }
}

class Label extends WidgetType {
  constructor(text) { super(); this.text = text; }
  eq(o) { return o.text === this.text; }
  toDOM() {
    const s = document.createElement("span");
    s.className = "cm-md-codeinfo";
    s.textContent = this.text;
    return s;
  }
}

const hide = Decoration.replace({});
const cls = (c) => Decoration.mark({ class: c });
const line = (c) => Decoration.line({ class: c });

// The lines the cursor (or a selection) is on, while the editor has focus: their marks are shown.
function activeLines(view) {
  const lines = new Set();
  if (!view.hasFocus) return lines;
  for (const r of view.state.selection.ranges) {
    const a = view.state.doc.lineAt(r.from).number, b = view.state.doc.lineAt(r.to).number;
    for (let n = a; n <= b; n++) lines.add(n);
  }
  return lines;
}

function build(view) {
  const { state } = view, doc = state.doc, out = [], active = activeLines(view);
  const lineNo = (pos) => doc.lineAt(pos).number;
  const shown = (from, to = from) => {
    for (let n = lineNo(from); n <= lineNo(to); n++) if (active.has(n)) return true;
    return false;
  };
  // A mark and the space after it: "# ", "> ", "- ".
  const withSpace = (to) => (doc.sliceString(to, to + 1) === " " ? to + 1 : to);
  const codeRanges = [];

  for (const { from, to } of view.visibleRanges) {
    syntaxTree(state).iterate({
      from, to,
      enter(node) {
        const name = node.name;
        const h = /^ATXHeading(\d)$/.exec(name);
        if (h) out.push(line("cm-md-h" + h[1]).range(doc.lineAt(node.from).from));
        else if (name === "HeaderMark") {
          if (!shown(node.from)) out.push(hide.range(node.from, withSpace(node.to)));
        } else if (name === "StrongEmphasis") out.push(cls("cm-md-strong").range(node.from, node.to));
        else if (name === "Emphasis") out.push(cls("cm-md-em").range(node.from, node.to));
        else if (name === "Strikethrough") out.push(cls("cm-md-strike").range(node.from, node.to));
        else if (name === "EmphasisMark" || name === "StrikethroughMark") {
          if (!shown(node.from) && node.to > node.from) out.push(hide.range(node.from, node.to));
        } else if (name === "InlineCode") {
          codeRanges.push([node.from, node.to]);
          out.push(cls("cm-md-icode").range(node.from, node.to));
          if (!shown(node.from)) {
            const n = node.node, first = n.firstChild, last = n.lastChild;
            if (first && first.name === "CodeMark") out.push(hide.range(first.from, first.to));
            if (last && last.name === "CodeMark" && last.from > (first ? first.to : node.from)) out.push(hide.range(last.from, last.to));
          }
          return false;
        } else if (name === "FencedCode" || name === "CodeBlock") {
          codeRanges.push([node.from, node.to]);
          const a = lineNo(node.from), b = lineNo(node.to), open = shown(node.from, node.to);
          for (let n = a; n <= b; n++) {
            const l = doc.line(n);
            out.push(line("cm-md-code" + (n === a ? " cm-md-code-first" : "") + (n === b ? " cm-md-code-last" : "")).range(l.from));
          }
          if (name === "FencedCode" && !open) {
            const first = doc.line(a), last = doc.line(b);
            const info = node.node.getChild("CodeInfo");
            const lang = info ? doc.sliceString(info.from, info.to) : "";
            if (first.to > first.from) out.push(Decoration.replace({ widget: new Label(lang) }).range(first.from, first.to));
            if (b > a && last.to > last.from && /^\s*(```|~~~)/.test(last.text)) out.push(hide.range(last.from, last.to));
          }
          return false;
        } else if (name === "Blockquote") {
          for (let n = lineNo(node.from); n <= lineNo(node.to); n++) out.push(line("cm-md-quote").range(doc.line(n).from));
        } else if (name === "QuoteMark") {
          if (!shown(node.from)) out.push(hide.range(node.from, withSpace(node.to)));
        } else if (name === "ListMark") {
          const item = node.node.parent, task = item && item.getChild("Task");
          const marker = task && task.getChild("TaskMarker");
          if (marker) {
            const done = /x/i.test(doc.sliceString(marker.from, marker.to));
            if (done) out.push(cls("cm-md-task-done").range(withSpace(marker.to), task.to));
            if (!shown(node.from)) out.push(Decoration.replace({ widget: new TaskBox(done) }).range(node.from, withSpace(marker.to)));
          } else if (item && item.parent && item.parent.name === "BulletList") {
            if (!shown(node.from)) out.push(Decoration.replace({ widget: new Bullet() }).range(node.from, node.to));
          } else out.push(cls("cm-md-listmark").range(node.from, node.to));
        } else if (name === "HorizontalRule") {
          out.push(line("cm-md-hr-line").range(doc.lineAt(node.from).from));
          if (!shown(node.from)) out.push(Decoration.replace({ widget: new Rule() }).range(node.from, node.to));
        } else if (name === "Image") {
          const url = node.node.getChild("URL"), text = doc.sliceString(node.from, node.to);
          const src = url ? doc.sliceString(url.from, url.to) : "";
          if (!shown(node.from) && SAFE_IMG.test(src)) {
            const alt = (/^!\[([^\]]*)\]/.exec(text) || ["", ""])[1];
            out.push(Decoration.replace({ widget: new Picture(src, alt) }).range(node.from, node.to));
          }
          return false;
        } else if (name === "Link") {
          const n = node.node, marks = n.getChildren("LinkMark"), url = n.getChild("URL");
          const href = url ? doc.sliceString(url.from, url.to) : "";
          const ref = REF_URL.exec(href);
          const look = ref ? `cm-md-ref cm-md-ref-${ref[1] === "tickets" ? "ticket" : "article"}` : "cm-md-link";
          if (marks.length >= 2) {
            out.push(cls(look).range(marks[0].to, marks[1].from));
            if (!shown(node.from)) {
              out.push(hide.range(marks[0].from, marks[0].to));
              out.push(hide.range(marks[1].from, node.to));
            }
          }
          return false;
        } else if (name === "Table") {
          for (let n = lineNo(node.from); n <= lineNo(node.to); n++) out.push(line("cm-md-table").range(doc.line(n).from));
          return false;
        }
        return undefined;
      },
    });
    // #T-0001 in the text (not in code): a badge.
    const text = doc.sliceString(from, to);
    for (const m of text.matchAll(MENTION)) {
      const a = from + m.index + m[1].length, b = a + m[2].length;
      if (!codeRanges.some(([s, e]) => a >= s && b <= e)) out.push(cls("cm-md-ref cm-md-ref-ticket").range(a, b));
    }
  }
  return Decoration.set(out, true);
}

const livePreview = ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = build(view); }
  update(u) {
    if (u.docChanged || u.viewportChanged || u.selectionSet || u.focusChanged || syntaxTree(u.startState) !== syntaxTree(u.state)) {
      this.decorations = build(u.view);
    }
  }
}, {
  decorations: (v) => v.decorations,
  eventHandlers: {
    mousedown(ev, view) {
      // A click on a checkbox ticks it, without moving the cursor there.
      const box = ev.target.closest && ev.target.closest(".cm-md-task-box");
      if (!box) return false;
      ev.preventDefault();
      const pos = view.posAtDOM(box), l = view.state.doc.lineAt(pos);
      const m = /\[([ xX])\]/.exec(l.text.slice(pos - l.from));
      if (!m) return true;
      const at = pos + m.index + 1;
      view.dispatch({ changes: { from: at, to: at + 1, insert: m[1] === " " ? "x" : " " } });
      return true;
    },
  },
});

// Markdown with GitHub's additions (tables, ~~strike~~, - [ ] tasks). "text\n---" is a line,
// not a heading, like on the saved page (common/markdown.py). Code blocks aren't colored here.
const noSetext = { remove: ["SetextHeading"] };
// Same language data as the package's own, so its list commands (Enter carries the list on) work here.
const mdData = markdownLanguage.data;
const mdLanguage = new Language(mdData, parser.configure([GFM, noSetext, { props: [languageDataProp.add({ Document: mdData })] }]), [], "markdown");

function create(parent, opts) {
  let silent = false;
  const keys = (opts.keys || []).map(([key, run]) => ({ key, run: () => { run(); return true; }, preventDefault: true }));
  const view = new EditorView({
    parent,
    state: EditorState.create({
      doc: opts.doc || "",
      extensions: [
        history(),
        Prec.highest(keymap.of(keys)),
        keymap.of([{ key: "Enter", run: insertNewlineContinueMarkup }, { key: "Backspace", run: deleteMarkupBackward },
                   ...defaultKeymap, ...historyKeymap]),
        mdLanguage.extension,
        EditorView.lineWrapping,
        livePreview,
        placeholderText(opts.placeholder || ""),
        EditorView.contentAttributes.of({ spellcheck: "true", "aria-label": opts.label || "", "aria-multiline": "true" }),
        EditorView.updateListener.of((u) => { if (u.docChanged && !silent && opts.onChange) opts.onChange(u.state.doc.toString()); }),
        EditorView.domEventHandlers({
          paste(ev) {
            const files = Array.from(ev.clipboardData.files || []);
            if (files.length && opts.onFiles) { ev.preventDefault(); opts.onFiles(files); return true; }
            const html = ev.clipboardData.getData("text/html");
            const md = html && opts.htmlToMarkdown && opts.htmlToMarkdown(html);
            if (md) { ev.preventDefault(); api.replace(api.selectionStart, api.selectionEnd, md); return true; }
            return false;
          },
          drop(ev) {
            if (ev.dataTransfer && ev.dataTransfer.files.length && opts.onFiles) {
              ev.preventDefault();
              opts.onFiles(Array.from(ev.dataTransfer.files));
              return true;
            }
            return false;
          },
          click(ev) {
            // Ctrl+click (⌘ on a Mac) opens a link or a ticket.
            if (!(ev.ctrlKey || ev.metaKey)) return false;
            const pos = view.posAtCoords({ x: ev.clientX, y: ev.clientY });
            if (pos == null) return false;
            let n = syntaxTree(view.state).resolveInner(pos, 1);
            while (n && n.name !== "Link") n = n.parent;
            const url = n && n.getChild("URL");
            if (url) { window.open(view.state.doc.sliceString(url.from, url.to), "_blank", "noopener"); return true; }
            const l = view.state.doc.lineAt(pos);
            for (const m of l.text.matchAll(MENTION)) {
              const a = l.from + m.index + m[1].length;
              if (pos >= a && pos <= a + m[2].length) {
                window.open(`/tickets/${Number(m[2].slice(3))}/`, "_blank", "noopener");
                return true;
              }
            }
            return false;
          },
        }),
      ],
    }),
  });

  // The same calls as a textarea (value, selectionStart/End, focus) plus replace(), so the toolbar works on both.
  const api = {
    view,
    get value() { return view.state.doc.toString(); },
    set value(text) {
      if (text === view.state.doc.toString()) return;
      silent = true;
      view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: text } });
      silent = false;
    },
    get selectionStart() { return view.state.selection.main.from; },
    get selectionEnd() { return view.state.selection.main.to; },
    select(a, b = a) {
      const len = view.state.doc.length;
      view.dispatch({ selection: { anchor: Math.min(a, len), head: Math.min(b, len) }, scrollIntoView: true });
    },
    focus() { view.focus(); },
    replace(start, end, text, selStart, selEnd) {
      const a = selStart ?? start + text.length;
      view.dispatch({ changes: { from: start, to: end, insert: text }, selection: { anchor: a, head: selEnd ?? a },
                      scrollIntoView: true, userEvent: "input" });
      view.focus();
    },
    destroy() { view.destroy(); },
  };
  return api;
}

window.NoesisLive = { create };
