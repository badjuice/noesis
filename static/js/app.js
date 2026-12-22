/* Noesis: small browser behaviours. Everything else is server-rendered (Django + HTMX). */
(function () {
  "use strict";
  const root = document.documentElement;
  const csrf = () => JSON.parse(document.body.getAttribute("hx-headers") || "{}")["X-CSRFToken"];
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));

  function post(url, data) {
    const body = data instanceof FormData ? data : new URLSearchParams(data);
    return fetch(url, { method: "POST", body, headers: { "X-CSRFToken": csrf() }, credentials: "same-origin" });
  }

  /* ---------------------------------------------------------- confirm dialog */
  // A styled replacement for window.confirm(). Resolves true/false.
  window.noesisConfirm = function (message, okLabel) {
    return new Promise((resolve) => {
      const d = document.createElement("dialog");
      d.className = "card fixed inset-0 m-auto h-fit w-[calc(100%-2rem)] max-w-sm p-5 text-foreground backdrop:bg-black/50";
      d.innerHTML = '<p class="text-sm"></p><div class="mt-5 flex justify-end gap-2">' +
        '<button type="button" class="btn btn-outline" value="no"></button>' +
        '<button type="button" class="btn btn-primary" value="yes"></button></div>';
      d.querySelector("p").textContent = message;
      const [no, yes] = d.querySelectorAll("button");
      no.textContent = root.lang === "pt" ? "Cancelar" : "Cancel";
      yes.textContent = okLabel || "OK";
      document.body.appendChild(d);
      const done = (v) => { d.close(); d.remove(); resolve(v); };
      no.onclick = () => done(false);
      yes.onclick = () => done(true);
      d.addEventListener("cancel", () => done(false));
      d.showModal();
      yes.focus();
    });
  };

  /* ---------------------------------------------------------- appearance (Preferences page) */
  // The theme and light / dark buttons apply straight away and are saved without pressing Save.
  const prefersDark = window.matchMedia("(prefers-color-scheme: dark)");
  function applyMode() {
    const mode = root.dataset.mode;
    root.classList.toggle("dark", mode === "dark" || (mode === "system" && prefersDark.matches));
  }
  document.addEventListener("change", (ev) => {
    const input = ev.target;
    if (!input.closest("[data-appearance]") || input.type !== "radio") return;
    if (input.name === "theme") root.dataset.theme = input.value;
    if (input.name === "color_mode") { root.dataset.mode = input.value; applyMode(); }
    post("/preferences/appearance/", { theme: root.dataset.theme, color_mode: root.dataset.mode });
  });
  prefersDark.addEventListener("change", () => { if (root.dataset.mode === "system") applyMode(); });

  document.addEventListener("click", (ev) => {
    if (ev.target.closest("[data-toggle-sidebar]")) {
      const sb = $("#sidebar");
      const open = sb.classList.toggle("hidden") === false;
      sb.classList.toggle("flex", open);
      $("#sidebar-backdrop").classList.toggle("hidden", !open);
    }
  });

  /* ---------------------------------------------------------- menus (<details data-menu>) */
  // Close an open menu when clicking elsewhere or pressing Escape.
  document.addEventListener("click", (ev) => {
    $$("details[data-menu][open]").forEach((d) => { if (!d.contains(ev.target)) d.open = false; });
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") $$("details[data-menu][open]").forEach((d) => { d.open = false; });
  });

  /* ---------------------------------------------------------- show / hide by another field */
  // <div data-show-if="id_eq_kind:desktop,laptop"> is visible only when that select has one of those values.
  function applyShowIf() {
    $$("[data-show-if]").forEach((el) => {
      const [id, values] = el.dataset.showIf.split(":");
      const src = document.getElementById(id);
      if (!src) return;
      el.classList.toggle("is-hidden", !values.split(",").includes(src.value));
    });
  }
  document.addEventListener("change", (ev) => { if (ev.target.matches("select")) applyShowIf(); });

  /* ---------------------------------------------------------- Markdown editor */
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform);
  const PT = root.lang === "pt";
  const SAMPLE = PT
    ? { bold: "texto em negrito", italic: "texto em itálico", code: "código", link: "texto do link" }
    : { bold: "bold text", italic: "italic text", code: "code", link: "link text" };

  // Replace part of a textarea the way typing does, so the browser's undo (Ctrl+Z) still works.
  function replaceRange(ta, start, end, text, selStart, selEnd) {
    ta.focus();
    ta.setSelectionRange(start, end);
    let done = false;
    try { done = document.execCommand(text ? "insertText" : "delete", false, text); } catch (e) { done = false; }
    if (!done || ta.value.slice(start, start + text.length) !== text) {
      ta.setRangeText(text, start, end, "end");
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    }
    const a = selStart ?? start + text.length;
    ta.setSelectionRange(a, selEnd ?? a);
  }
  function insertAtCursor(ta, text) {
    replaceRange(ta, ta.selectionStart, ta.selectionEnd, text);
  }

  // **bold**, _italic_, `code`: wrap the selection, or take the markers off when they are already there.
  function wrap(ta, before, after, sample) {
    const v = ta.value;
    let s = ta.selectionStart, e = ta.selectionEnd;
    while (e > s && /\s/.test(v[e - 1])) e--;  // a double-click can take the space after a word
    while (s < e && /\s/.test(v[s])) s++;
    const sel = v.slice(s, e);
    if (v.slice(s - before.length, s) === before && v.slice(e, e + after.length) === after) {
      return replaceRange(ta, s - before.length, e + after.length, sel, s - before.length, e - before.length);
    }
    if (sel.length >= before.length + after.length && sel.startsWith(before) && sel.endsWith(after)) {
      const inner = sel.slice(before.length, sel.length - after.length);
      return replaceRange(ta, s, e, inner, s, s + inner.length);
    }
    const inner = sel || sample;
    replaceRange(ta, s, e, before + inner + after, s + before.length, s + before.length + inner.length);
  }

  // The whole lines the selection touches.
  function selectedLines(ta) {
    const v = ta.value;
    const s = v.lastIndexOf("\n", ta.selectionStart - 1) + 1;
    let e = ta.selectionEnd;
    if (e > s && e > ta.selectionStart && v[e - 1] === "\n") e--;  // a selection ending at a line start leaves that line out
    const nl = v.indexOf("\n", e);
    return { s, e: nl === -1 ? v.length : nl, lines: v.slice(s, nl === -1 ? v.length : nl).split("\n") };
  }
  const MARKER = /^(?:[-*+] \[[ xX]\] |[-*+] |\d+[.)] |> ?|#{1,6} )/;
  const IS_LIST = /^\s*(?:[-*+] |\d+[.)] )/;
  const LINE_KINDS = {
    heading: { has: /^(\s*)#{1,6} /, mark: () => "## " },
    bullets: { has: /^(\s*)[-*+] (?!\[[ xX]\] )/, mark: () => "- ", list: true },
    numbers: { has: /^(\s*)\d+[.)] /, mark: (i) => `${i + 1}. `, list: true },
    tasks: { has: /^(\s*)[-*+] \[[ xX]\] /, mark: () => "- [ ] ", list: true },
    quote: { has: /^(\s*)> ?/, mark: () => "> " },
  };
  // Headings, lists and quotes: add the marker to every line, or take it off when all lines have it.
  function toggleLines(ta, kind) {
    const k = LINE_KINDS[kind], v = ta.value;
    const { s, e, lines } = selectedLines(ta);
    const filled = lines.filter((l) => l.trim());
    const remove = filled.length > 0 && filled.every((l) => k.has.test(l));
    let n = 0;
    const out = lines.map((l) => {
      if (remove) return l.replace(k.has, "$1");
      if (!l.trim() && lines.length > 1) return l;
      const indent = l.match(/^\s*/)[0];
      return indent + k.mark(n++) + l.slice(indent.length).replace(MARKER, "");
    });
    let text = out.join("\n"), lead = "", tail = "";
    if (k.list && !remove) {
      // Markdown only starts a list after an empty line, and text right after a list joins its last item.
      const prev = v.slice(v.lastIndexOf("\n", s - 2) + 1, Math.max(s - 1, 0));
      const next = v.slice(e + 1, v.indexOf("\n", e + 1) === -1 ? v.length : v.indexOf("\n", e + 1));
      if (s > 0 && prev.trim() && !IS_LIST.test(prev)) lead = "\n";
      if (e < v.length && next.trim() && !IS_LIST.test(next)) tail = "\n";
    }
    text = lead + text + tail;
    if (lines.length === 1) {
      const c = s + lead.length + out[0].length - (lines[0].length - (ta.selectionEnd - s));
      const at = Math.min(Math.max(c, s + lead.length), s + lead.length + out[0].length);
      return replaceRange(ta, s, e, text, at);
    }
    replaceRange(ta, s, e, text, s + lead.length, s + lead.length + out.join("\n").length);
  }

  function code(ta) {
    const sel = ta.value.slice(ta.selectionStart, ta.selectionEnd);
    if (!sel.includes("\n")) return wrap(ta, "`", "`", SAMPLE.code);
    const { s, e } = selectedLines(ta), block = ta.value.slice(s, e);
    replaceRange(ta, s, e, "```\n" + block + "\n```", s + 4, s + 4 + block.length);
  }

  function link(ta) {
    const s = ta.selectionStart, e = ta.selectionEnd, sel = ta.value.slice(s, e).trim();
    if (/^https?:\/\/\S+$/.test(sel)) {
      return replaceRange(ta, s, e, `[${SAMPLE.link}](${sel})`, s + 1, s + 1 + SAMPLE.link.length);
    }
    const label = sel || SAMPLE.link, url = "https://";
    const at = s + label.length + 3;
    replaceRange(ta, s, e, `[${label}](${url})`, sel ? at : s + 1, sel ? at + url.length : s + 1 + label.length);
  }

  function mention(ta, codeText) {
    const s = ta.selectionStart, before = ta.value[s - 1];
    const after = ta.value[ta.selectionEnd];
    const text = (s > 0 && before && !/\s/.test(before) ? " " : "") + "#" + codeText + (after && /\s/.test(after) ? "" : " ");
    insertAtCursor(ta, text);
  }

  // Text from the rendered view back to Markdown. Written so that text read and not changed comes back as it was:
  // single line breaks (the app renders them), "- " lists, checklists, #T-0001 mentions, tables.
  const escHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  let richTd = null;
  function richTurndown() {
    if (richTd || !window.TurndownService) return richTd;
    const td = new TurndownService({ headingStyle: "atx", codeBlockStyle: "fenced", bulletListMarker: "-", emDelimiter: "_",
                                     strongDelimiter: "**", hr: "---", br: "" });
    td.escape = (s) => s
      .replace(/\\(?=[\\`*_{}\[\]()#+\-.!|>~])/g, "\\\\")
      .replace(/[*`[\]]/g, "\\$&")
      .replace(/(^|[^\p{L}\p{N}])_|_(?=[^\p{L}\p{N}]|$)/gu, (m) => m.replace("_", "\\_"))  // snake_case stays as it is
      .replace(/^(#{1,6} |>|[-+] )/gm, "\\$1")
      .replace(/^(\d+)([.)]) /gm, "$1\\$2 ");
    td.remove(["script", "style", "meta"]);
    td.addRule("mention", {
      filter: (n) => n.nodeName === "A" && /^#T-\d{4,}$/.test(n.textContent.trim()) && /^\/tickets\/\d+\/$/.test(n.getAttribute("href") || ""),
      replacement: (c, n) => n.textContent.trim(),
    });
    td.addRule("taskBox", { filter: (n) => n.nodeName === "SPAN" && n.classList.contains("task-box"), replacement: () => "" });
    td.addRule("listItem", {
      filter: "li",
      replacement(content, node, options) {
        let prefix = options.bulletListMarker + " ";
        const parent = node.parentNode;
        if (parent.nodeName === "OL") {
          const start = parent.getAttribute("start"), i = Array.prototype.indexOf.call(parent.children, node);
          prefix = (start ? Number(start) + i : i + 1) + ". ";
        }
        const box = node.querySelector(":scope > .task-box, :scope > p > .task-box");
        if (box) prefix += box.classList.contains("task-done") ? "[x] " : "[ ] ";
        else if (node.classList.contains("task")) prefix += "[ ] ";
        content = content.replace(/^\n+/, "").replace(/\n+$/, "\n").replace(/\n/gm, "\n    ");  // 4 spaces: nested lists
        return prefix + content + (node.nextSibling && !/\n$/.test(content) ? "\n" : "");
      },
    });
    td.addRule("table", {
      filter: "table",
      replacement(c, node) {
        const rows = Array.from(node.rows).map((r) => Array.from(r.cells).map((cell) =>
          td.turndown(cell.innerHTML).replace(/\n+/g, " ").replace(/\|/g, "\\|").trim()));
        if (!rows.length) return "";
        const w = Math.max(...rows.map((r) => r.length));
        const line = (r) => "| " + Array.from({ length: w }, (_, i) => r[i] || "").join(" | ") + " |";
        return "\n\n" + [line(rows[0]), "|" + " --- |".repeat(w), ...rows.slice(1).map(line)].join("\n") + "\n\n";
      },
    });
    return (richTd = td);
  }

  async function uploadInto(editor, files) {
    const ta = $("textarea", editor), status = $("[data-md-status]", editor);
    for (const file of files) {
      status.textContent = (PT ? "A enviar " : "Uploading ") + file.name + "…";
      const fd = new FormData();
      fd.append("file", file, file.name || "pasted.png");
      try {
        const res = await post("/files/upload/", fd);
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || res.statusText);
        const label = data.name.replace(/[\[\]]/g, "");
        const md = data.is_image ? `![${label}](${data.url})` : `[${label}](${data.url})`;
        const html = data.is_image ? `<img src="${escHtml(data.url)}" alt="${escHtml(label)}">` : `<a href="${escHtml(data.url)}">${escHtml(label)}</a>`;
        if (editor._rich && editor._rich()) editor._insertHtml(html);
        else insertAtCursor(ta, md + "\n");
        status.textContent = "";
      } catch (err) {
        status.textContent = err.message;
      }
    }
  }

  function setupEditor(editor) {
    if (editor.dataset.ready) return;
    editor.dataset.ready = "1";
    const ta = $("textarea", editor), rich = $("[data-md-rich]", editor);
    const tools = $$(".md-tool", editor), picker = $("[data-md-file]", editor);
    const pop = $("[data-md-mention]", editor), popInput = $("input", pop), mentionBtn = $("[data-md-cmd=mention]", editor);
    if (isMac) tools.forEach((b) => { b.title = b.title.replace("Ctrl+", "⌘"); });

    /* The two views. Plain text is the Markdown itself; Markdown shows it rendered, and both can be typed in.
       The textarea is what the form sends: the rendered view writes back to it as it changes. */
    let mode = "plain", syncing = false, syncTimer = 0, lastRange = null, renderSeq = 0;
    const isRich = () => mode === "rich";
    editor._rich = isRich;
    const ex = (c, v) => { try { return document.execCommand(c, false, v); } catch (e) { return false; } };
    rich.dataset.placeholder = ta.placeholder || "";

    function inRich(node) { return node && (node === rich || rich.contains(node)); }
    document.addEventListener("selectionchange", () => {
      const sel = getSelection();
      if (isRich() && sel.rangeCount && inRich(sel.anchorNode)) lastRange = sel.getRangeAt(0).cloneRange();
    });
    function restoreRange() {
      rich.focus();
      const sel = getSelection();
      if (lastRange && inRich(lastRange.startContainer)) { sel.removeAllRanges(); sel.addRange(lastRange); return; }
      const r = document.createRange();  // nowhere yet: the end of the text
      r.selectNodeContents(rich);
      r.collapse(false);
      sel.removeAllRanges();
      sel.addRange(r);
    }
    function closest(tags) {
      const sel = getSelection();
      for (let n = sel.rangeCount ? sel.anchorNode : null; n && n !== rich; n = n.parentNode) {
        if (n.nodeType === 1 && tags.includes(n.nodeName)) return n;
      }
      return null;
    }
    function unwrap(el) {
      el.replaceWith(...el.childNodes);
    }
    function addBox(li) {
      const box = document.createElement("span");
      box.className = "task-box";
      box.contentEditable = "false";
      (li.firstElementChild && li.firstElementChild.nodeName === "P" ? li.firstElementChild : li).prepend(box);
    }
    function tidyRich() {
      $$("li.task", rich).forEach((li) => { if (!li.querySelector(":scope > .task-box, :scope > p > .task-box")) addBox(li); });
      $$(".task-box", rich).forEach((b) => { b.contentEditable = "false"; $$(".sr-only", b).forEach((s) => s.remove()); });
      rich.classList.toggle("is-empty", !rich.textContent.trim() && !rich.querySelector("img, li, hr, table"));
    }
    function syncNow() {
      clearTimeout(syncTimer);
      if (!isRich() || !rich.dataset.dirty) return;
      delete rich.dataset.dirty;
      const td = richTurndown();
      if (!td) return;
      const md = td.turndown(rich).replace(/\n{3,}/g, "\n\n").trim();
      if (md === ta.value.trim()) return;
      syncing = true;
      ta.value = md;
      ta.dispatchEvent(new Event("input", { bubbles: true }));
      syncing = false;
    }
    function changed() {
      rich.dataset.dirty = "1";
      tidyRich();
      clearTimeout(syncTimer);
      syncTimer = setTimeout(syncNow, 200);
    }
    async function render() {
      const seq = ++renderSeq;
      const text = ta.value;
      let html = "";
      if (text.trim()) {
        rich.setAttribute("aria-busy", "true");
        const res = await post("/files/preview/", { text });
        html = await res.text();
        rich.removeAttribute("aria-busy");
      }
      if (seq !== renderSeq || !isRich()) return;
      rich.innerHTML = html || "<p><br></p>";
      delete rich.dataset.dirty;
      tidyRich();
    }
    // Markdown put in by the app (reused text, pasted rich text) is rendered first, then inserted where the cursor is.
    async function insertMarkdown(md) {
      const res = await post("/files/preview/", { text: md });
      editor._insertHtml(await res.text());
    }
    editor._insertHtml = (html) => {
      restoreRange();
      ex("insertHTML", html);
      changed();
    };
    editor._insertMarkdown = (md) => (isRich() ? insertMarkdown(md) : insertAtCursor(ta, md));

    function setMode(next, focus) {
      if (next === mode) return;
      if (isRich()) syncNow();
      const height = ta.offsetHeight;
      mode = next;
      try { localStorage.setItem("noesis-md-view", next); } catch (e) { /* private mode */ }
      $$("[data-md-tab]", editor).forEach((t) => {
        const on = t.dataset.mdTab === next;
        t.classList.toggle("bg-muted", on);
        t.setAttribute("aria-pressed", on);
      });
      closeMention(false);
      ta.classList.toggle("is-hidden", isRich());
      rich.classList.toggle("is-hidden", !isRich());
      rich.contentEditable = isRich() ? "true" : "false";
      if (height) rich.style.minHeight = height + "px";
      if (!isRich()) return focus && ta.focus();
      lastRange = null;
      render().then(() => { if (focus) restoreRange(); });
    }
    $$("[data-md-tab]", editor).forEach((tab) => tab.addEventListener("click", () => setMode(tab.dataset.mdTab, true)));

    // Text changed by something else (reused text, a reply filled in by the page): show it again.
    ta.addEventListener("input", () => { if (isRich() && !syncing) render(); });
    // A required field left empty: the browser can't point at a hidden textarea, so show it.
    ta.addEventListener("invalid", () => { if (isRich()) setMode("plain", true); });
    rich.addEventListener("input", changed);
    rich.addEventListener("focusout", syncNow);
    rich.addEventListener("click", (ev) => {
      const box = ev.target.closest(".task-box");
      if (box && inRich(box)) { box.classList.toggle("task-done"); changed(); }
      const a = ev.target.closest("a");
      if (a && inRich(a) && (ev.ctrlKey || ev.metaKey)) window.open(a.href, "_blank", "noopener");  // Ctrl+click opens a link
    });
    if (ta.form) ta.form.addEventListener("submit", syncNow, true);
    try { ex("defaultParagraphSeparator", "p"); } catch (e) { /* older browsers */ }

    function richCmd(cmd) {
      if (cmd === "bold") ex("bold");
      else if (cmd === "italic") ex("italic");
      else if (cmd === "heading") ex("formatBlock", closest(["H1", "H2", "H3", "H4", "H5", "H6"]) ? "<p>" : "<h2>");
      else if (cmd === "bullets" || cmd === "numbers") {
        const li = closest(["LI"]);
        if (li && li.classList.contains("task")) $$(":scope > li", li.parentNode).forEach((i) => {
          i.classList.remove("task");
          $$(":scope > .task-box, :scope > p > .task-box", i).forEach((b) => b.remove());
        });
        ex(cmd === "bullets" ? "insertUnorderedList" : "insertOrderedList");
      } else if (cmd === "tasks") {
        const li = closest(["LI"]);
        if (li && li.classList.contains("task")) {
          $$(":scope > li", li.parentNode).forEach((i) => {
            i.classList.remove("task");
            $$(":scope > .task-box, :scope > p > .task-box", i).forEach((b) => b.remove());
          });
        } else {
          if (!li || li.parentNode.nodeName !== "UL") ex("insertUnorderedList");
          const sel = getSelection(), range = sel.rangeCount && sel.getRangeAt(0);
          $$("li", rich).filter((i) => range && range.intersectsNode(i) && !i.querySelector("li"))
            .forEach((i) => i.classList.add("task"));
        }
      } else if (cmd === "quote") {
        const q = closest(["BLOCKQUOTE"]);
        if (q) unwrap(q); else ex("formatBlock", "<blockquote>");
      } else if (cmd === "code") {
        const c = closest(["CODE"]);
        if (c) unwrap(c.parentNode.nodeName === "PRE" ? c.parentNode : c);
        else {
          const text = getSelection().toString() || SAMPLE.code;
          ex("insertHTML", text.includes("\n") ? `<pre><code>${escHtml(text)}</code></pre><p><br></p>` : `<code>${escHtml(text)}</code>&#8203;`);
        }
      } else if (cmd === "link") {
        const a = closest(["A"]);
        const saved = getSelection().rangeCount ? getSelection().getRangeAt(0).cloneRange() : null;
        const url = window.prompt(PT ? "Endereço do link:" : "Link address:", a ? a.getAttribute("href") : "https://");
        if (saved) { lastRange = saved; restoreRange(); }
        if (url === null) return;
        if (a) { if (url.trim()) a.setAttribute("href", url.trim()); else unwrap(a); }
        else if (url.trim() && url.trim() !== "https://") {
          const text = getSelection().toString() || url.trim();
          ex("insertHTML", `<a href="${escHtml(url.trim())}">${escHtml(text)}</a>`);
        }
      }
      tidyRich();
      changed();
    }

    const run = (cmd) => {
      if (cmd === "mention") return pop.classList.contains("is-hidden") ? openMention() : closeMention(true);
      if (cmd === "attach") return picker.click();
      if (isRich()) return richCmd(cmd);
      if (cmd === "bold") wrap(ta, "**", "**", SAMPLE.bold);
      else if (cmd === "italic") wrap(ta, "_", "_", SAMPLE.italic);
      else if (cmd === "code") code(ta);
      else if (cmd === "link") link(ta);
      else if (LINE_KINDS[cmd]) toggleLines(ta, cmd);
    };

    /* Toolbar: one Tab stop; the arrow keys move between the buttons. */
    tools.forEach((b, i) => { b.tabIndex = i === 0 ? 0 : -1; });
    const bar = $(".md-toolbar", editor);
    bar.addEventListener("mousedown", (ev) => { if (ev.target.closest(".md-tool")) ev.preventDefault(); });  // keep the selection
    bar.addEventListener("click", (ev) => {
      const b = ev.target.closest(".md-tool");
      if (b) run(b.dataset.mdCmd);
    });
    bar.addEventListener("keydown", (ev) => {
      const i = tools.indexOf(document.activeElement);
      const j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tools.length - 1 }[ev.key];
      if (i < 0 || j === undefined) return;
      ev.preventDefault();
      const to = tools[(j + tools.length) % tools.length];
      tools.forEach((b) => { b.tabIndex = b === to ? 0 : -1; });
      to.focus();
    });

    /* Ticket mention: search, then insert #T-0001 where the cursor was. */
    function openMention() {
      pop.classList.remove("is-hidden");
      const shell = pop.parentElement;
      pop.style.left = Math.max(6, Math.min(mentionBtn.offsetLeft, shell.clientWidth - pop.offsetWidth - 6)) + "px";
      pop.style.top = mentionBtn.offsetTop + mentionBtn.offsetHeight + 4 + "px";
      mentionBtn.setAttribute("aria-expanded", "true");
      popInput.value = "";
      popInput.focus();
      htmx.trigger(popInput, "md-open");
    }
    function closeMention(focusText) {
      if (pop.classList.contains("is-hidden")) return;
      pop.classList.add("is-hidden");
      mentionBtn.setAttribute("aria-expanded", "false");
      if (focusText) (isRich() ? restoreRange() : ta.focus());
    }
    const options = () => $$("[data-mention], [data-mention-article]", pop);
    pop.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-mention], [data-mention-article]");
      if (!b) return;
      closeMention(true);
      const title = (b.dataset.title || "").replace(/[\[\]]/g, "");
      if (isRich()) {
        const html = b.dataset.mention ? escHtml("#" + b.dataset.mention)
          : `<a href="${escHtml(b.dataset.mentionArticle)}">${escHtml(title)}</a>`;
        editor._insertHtml(html + "&nbsp;");
      } else if (b.dataset.mention) mention(ta, b.dataset.mention);
      else {
        const s = ta.selectionStart, before = ta.value[s - 1], after = ta.value[ta.selectionEnd];
        insertAtCursor(ta, (s > 0 && before && !/\s/.test(before) ? " " : "") + `[${title}](${b.dataset.mentionArticle})`
          + (after && /\s/.test(after) ? "" : " "));
      }
    });
    pop.addEventListener("keydown", (ev) => {
      const list = options(), i = list.indexOf(document.activeElement);
      if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); closeMention(true); }
      else if (ev.key === "Enter" && ev.target === popInput) { ev.preventDefault(); if (list[0]) list[0].click(); }
      else if (ev.key === "ArrowDown") { ev.preventDefault(); (list[i + 1] || list[0])?.focus(); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); i <= 0 ? popInput.focus() : list[i - 1].focus(); }
    });
    document.addEventListener("click", (ev) => { if (!pop.contains(ev.target) && !mentionBtn.contains(ev.target)) closeMention(false); });

    /* Shortcuts, and lists that carry on when Enter is pressed. */
    const shortcuts = (ev) => {
      if (ev.isComposing) return false;
      const mod = isMac ? ev.metaKey : ev.ctrlKey;
      if (mod && !ev.altKey && !ev.shiftKey && ["b", "i", "k"].includes(ev.key.toLowerCase())) {
        ev.preventDefault();
        run({ b: "bold", i: "italic", k: "link" }[ev.key.toLowerCase()]);
        return true;
      }
      if (mod && ev.key === "Enter" && ta.form) {
        ev.preventDefault();
        syncNow();
        ta.form.requestSubmit ? ta.form.requestSubmit() : ta.form.submit();
        return true;
      }
      return false;
    };
    rich.addEventListener("keydown", shortcuts);
    ta.addEventListener("keydown", (ev) => {
      if (ev.isComposing || shortcuts(ev)) return;
      const mod = isMac ? ev.metaKey : ev.ctrlKey;
      if (ev.key !== "Enter" || mod || ev.shiftKey || ev.altKey || ta.selectionStart !== ta.selectionEnd) return;
      const v = ta.value, pos = ta.selectionStart, ls = v.lastIndexOf("\n", pos - 1) + 1;
      const le = v.indexOf("\n", pos) === -1 ? v.length : v.indexOf("\n", pos);
      const m = v.slice(ls, pos).match(/^(\s*)([-*+] \[[ xX]\] |[-*+] |(\d+)([.)]) |> )(.*)$/);
      if (!m) return;
      ev.preventDefault();
      if (!m[5].trim() && !v.slice(pos, le).trim()) return replaceRange(ta, ls, le, "");  // Enter on an empty item ends the list
      const next = m[3] ? `${Number(m[3]) + 1}${m[4]} ` : m[2].replace(/\[[xX]\]/, "[ ]");
      insertAtCursor(ta, "\n" + m[1] + next);
    });

    ta.addEventListener("paste", (ev) => {
      const files = Array.from(ev.clipboardData.files || []);
      if (files.length) { ev.preventDefault(); uploadInto(editor, files); return; }
      // Rich text (from a web page, Word, an e-mail) is converted to Markdown.
      const html = ev.clipboardData.getData("text/html");
      if (html && window.TurndownService) {
        ev.preventDefault();
        const md = new TurndownService({ headingStyle: "atx", codeBlockStyle: "fenced", bulletListMarker: "-" })
          .remove(["script", "style", "meta"]).turndown(html);
        insertAtCursor(ta, md);
      }
    });
    rich.addEventListener("paste", (ev) => {
      const files = Array.from(ev.clipboardData.files || []);
      ev.preventDefault();
      if (files.length) return uploadInto(editor, files);
      const html = ev.clipboardData.getData("text/html"), text = ev.clipboardData.getData("text/plain");
      if (html && window.TurndownService) {
        lastRange = getSelection().rangeCount ? getSelection().getRangeAt(0).cloneRange() : lastRange;
        const md = new TurndownService({ headingStyle: "atx", codeBlockStyle: "fenced", bulletListMarker: "-" })
          .remove(["script", "style", "meta"]).turndown(html);
        return insertMarkdown(md);
      }
      ex("insertText", text);
      changed();
    });

    // The view chosen last time, in every editor.
    let saved = "plain";
    try { saved = localStorage.getItem("noesis-md-view") || "plain"; } catch (e) { /* private mode */ }
    if (saved === "rich") setMode("rich", false);

    editor.addEventListener("dragover", (ev) => { ev.preventDefault(); editor.classList.add("ring-2", "ring-primary/40"); });
    editor.addEventListener("dragleave", () => editor.classList.remove("ring-2", "ring-primary/40"));
    editor.addEventListener("drop", (ev) => {
      editor.classList.remove("ring-2", "ring-primary/40");
      if (ev.dataTransfer.files.length) { ev.preventDefault(); uploadInto(editor, Array.from(ev.dataTransfer.files)); }
    });
    picker.addEventListener("change", () => { uploadInto(editor, Array.from(picker.files)); picker.value = ""; });
  }

  /* ---------------------------------------------------------- record pickers (ticket form) */
  // A picker fills a group of fields from a saved contact or device and links the record.
  function fillGroup(group, data) {
    const map = JSON.parse(group.dataset.fieldMap);
    for (const [key, fieldId] of Object.entries(map)) {
      const el = document.getElementById(fieldId);
      if (!el || !(key in data)) continue;
      if (el.type === "checkbox") el.checked = !!data[key];
      else if (!("ownValue" in el.dataset) || !el.value.trim()) el.value = data[key] ?? "";
    }
    setLinked(group, data.id, data.label);
    applyShowIf();
    // A device brings the person who uses it, unless a requester was already chosen or typed.
    const requester = data.user && $("[data-picker-group=requester]");
    if (requester && !document.getElementById(requester.dataset.idField).value && !$("#id_req_name").value.trim()) {
      fillGroup(requester, { ...data.user, label: data.user.name });
    }
  }
  function setLinked(group, id, label) {
    const hidden = document.getElementById(group.dataset.idField);
    hidden.value = id || "";
    const linked = !!id;
    $$("input:not([type=hidden]):not([type=checkbox]):not([data-own-value]), textarea", group).forEach((el) => {
      if (!el.closest("[data-picker]")) el.readOnly = linked;
    });
    // A linked device decides these; they show its value but can't be changed here.
    $$("[data-follows-link]", group).forEach((el) => {
      el.classList.toggle("pointer-events-none", linked);
      el.tabIndex = linked ? -1 : 0;
      el.setAttribute("aria-disabled", linked);
    });
    $$("select", group).forEach((el) => {
      if (!el.closest("[data-picker]")) el.classList.toggle("pointer-events-none", linked);
    });
    const badge = $("[data-linked]", group);
    if (badge) {
      badge.classList.toggle("is-hidden", !linked);
      if (label) $("[data-linked-label]", badge).textContent = label;
    }
    const save = $("[data-save-option]", group);
    if (save) save.classList.toggle("is-hidden", linked);
    $$("[data-picker-results]", group).forEach((r) => (r.innerHTML = ""));
    if (group.dataset.pickerGroup === "requester") {
      // Let the equipment picker list this person's devices first.
      const eqInput = $("[data-picker-group=equipment] [data-picker] input");
      if (eqInput) eqInput.dataset.requester = id || "";
    }
  }
  document.addEventListener("click", (ev) => {
    const item = ev.target.closest("[data-pick]");
    if (item) {
      ev.preventDefault();
      const group = item.closest("[data-picker-group]") || $(`[data-picker-group=${item.dataset.group}]`);
      const data = JSON.parse(item.dataset.pick);
      data.label = item.dataset.label;
      fillGroup(group, data);
      const input = $("[data-picker] input", group);
      if (input) input.value = "";
    }
    const unlink = ev.target.closest("[data-unlink]");
    if (unlink) { ev.preventDefault(); setLinked(unlink.closest("[data-picker-group]"), ""); }
  });
  // The lists open on focus, so close them when the person moves on: click elsewhere, Tab away or Escape.
  const closePickers = (except) => $$("[data-picker]").forEach((p) => {
    if (p !== except) $$("[data-picker-results]", p).forEach((r) => (r.innerHTML = ""));
  });
  ["click", "focusin"].forEach((type) => document.addEventListener(type, (ev) => closePickers(ev.target.closest("[data-picker]"))));
  document.addEventListener("keydown", (ev) => {
    const picker = ev.key === "Escape" && ev.target.closest("[data-picker]");
    if (!picker || !$("[data-picker-results] *", picker)) return;
    ev.preventDefault(); // keep what was typed: a search box clears itself on Escape
    closePickers();
    $("input", picker).focus();
  });
  // A slow answer must not reopen a list the person already left.
  document.addEventListener("htmx:beforeSwap", (ev) => {
    if (ev.target.matches("[data-picker-results]") && !ev.target.closest("[data-picker]").contains(document.activeElement)) ev.detail.shouldSwap = false;
  });
  // Send the chosen requester along with equipment searches.
  document.addEventListener("htmx:configRequest", (ev) => {
    const req = ev.detail.elt.dataset && ev.detail.elt.dataset.requester;
    if (req) ev.detail.parameters.requester = req;
  });

  // Choosing a known model fills in its brand and type if they're still empty.
  document.addEventListener("change", (ev) => {
    if (ev.target.getAttribute("list") !== "known-models") return;
    const typed = ev.target.value.trim().toLowerCase();
    const known = $$("#known-models option").find((o) => o.value.toLowerCase() === typed);
    if (!known) return;
    const prefix = ev.target.id.replace(/model$/, "");
    ["brand", "kind"].forEach((name) => {
      const el = document.getElementById(prefix + name);
      if (el && !el.value) el.value = known.dataset[name];
    });
    applyShowIf();
  });

  /* ---------------------------------------------------------- reuse text (Markdown editor) */
  document.addEventListener("click", (ev) => {
    const item = ev.target.closest("[data-reuse-text]");
    if (!item) return;
    const editor = item.closest("[data-md-editor]"), ta = $("textarea", editor);
    item.closest("details").open = false;
    if (editor._rich && editor._rich()) return editor._insertMarkdown(item.dataset.reuseText);
    const before = ta.value.slice(0, ta.selectionStart);
    insertAtCursor(ta, (before && !before.endsWith("\n") ? "\n" : "") + item.dataset.reuseText);
    ta.focus();
  });

  /* ---------------------------------------------------------- checklists in saved text */
  // Where the text can still change (data-tasks="kind:id"), the boxes of "- [ ]" items tick and untick it.
  function setupTasks(scope) {
    $$("[data-tasks]", scope).forEach((area) => {
      $$(".task-box[data-task]", area).forEach((b) => {
        if (b.getAttribute("role")) return;
        const item = b.closest("li").cloneNode(true);
        $$(".sr-only, ul, ol", item).forEach((el) => el.remove());
        b.setAttribute("role", "checkbox");
        b.setAttribute("aria-checked", b.classList.contains("task-done"));
        b.setAttribute("aria-label", item.textContent.trim());
        b.tabIndex = 0;
      });
    });
  }
  async function toggleTask(b) {
    const area = b.closest("[data-tasks]");
    if (!area || b.dataset.busy) return;
    const done = !b.classList.contains("task-done");
    const show = (on) => { b.classList.toggle("task-done", on); b.setAttribute("aria-checked", on); };
    b.dataset.busy = "1";
    show(done);
    try {
      const res = await post("/files/task/", { target: area.dataset.tasks, index: b.dataset.task, done: done ? "1" : "0" });
      if (!res.ok) {
        show(!done);
        const data = await res.json().catch(() => ({}));
        if (await window.noesisConfirm(data.error || res.statusText, PT ? "Recarregar" : "Reload")) location.reload();
      }
    } catch (err) {
      show(!done);
    } finally {
      delete b.dataset.busy;
    }
  }
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-tasks] .task-box[role=checkbox]");
    if (b) { ev.preventDefault(); toggleTask(b); }
  });
  document.addEventListener("keydown", (ev) => {
    const b = ev.target.closest && ev.target.closest("[data-tasks] .task-box[role=checkbox]");
    if (b && (ev.key === " " || ev.key === "Enter")) { ev.preventDefault(); toggleTask(b); }
  });



  /* ---------------------------------------------------------- dropdowns with a mark */
  // {% iconselect %} puts one mark per option beside the <select>; show the chosen one.
  /* ---------------------------------------------------------- sortable list headings */
  // A heading click sorts by that column; a second click on it reverses the order (tickets/_sort_th.html).
  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-sort]");
    const input = btn && document.getElementById("sort-by");
    if (!input) return;
    const key = btn.dataset.sort, th = btn.closest("th");
    const now = input.value;
    input.value = now === key ? "-" + key : now === "-" + key ? key : (th.dataset.sortFirst || "") + key;
    $$("[data-sort-col]").forEach((h) => {
      const c = h.dataset.sortCol;
      h.setAttribute("aria-sort", input.value === c ? "ascending" : input.value === "-" + c ? "descending" : "none");
    });
    htmx.trigger(input.form, "submit");
  });

  // A page brought back from the browser's memory (Back/Forward) may be out of date: load it again.
  window.addEventListener("pageshow", (ev) => { if (ev.persisted) window.location.reload(); });

  function setupIconSelects(scope) {
    $$("[data-icon-select]", scope).forEach((box) => {
      const select = $("select", box);
      if (!select || select.dataset.iconReady) return;
      select.dataset.iconReady = "1";
      const show = () => $$(".select-mark > [data-v]", box).forEach((m) => { m.hidden = m.dataset.v !== select.value; });
      select.addEventListener("change", show);
      show();
      if (!select.multiple && select.size <= 1) iconList(box, select);
    });
  }

  // The open list of an icon dropdown: every option with its mark (a status dot, a priority arrow…),
  // so the right one is spotted before it is read. The <select> stays the real field: it keeps focus,
  // takes the arrow keys while closed, and gets the value and the change event.
  let iconListCount = 0;
  function iconList(box, select) {
    const id = "icon-list-" + ++iconListCount;
    let list = null, active = -1, typed = "", typedAt = 0;
    const markOf = (v) => {
      const m = $$(".select-mark > [data-v]", box).find((x) => x.dataset.v === v);
      return m ? m.innerHTML : "";
    };
    const items = () => (list ? $$("[role=option]", list) : []);
    const locked = () => select.disabled || select.classList.contains("pointer-events-none");
    const move = (i) => {
      const all = items();
      if (!all.length) return;
      active = Math.max(0, Math.min(all.length - 1, i));
      all.forEach((el, j) => el.classList.toggle("is-active", j === active));
      all[active].scrollIntoView({ block: "nearest" });
      select.setAttribute("aria-activedescendant", all[active].id);
    };
    const close = () => {
      if (!list) return;
      list.remove();
      list = null;
      select.setAttribute("aria-expanded", "false");
      select.removeAttribute("aria-activedescendant");
    };
    const choose = (i) => {
      const o = select.options[i];
      if (o && !o.disabled && select.value !== o.value) {
        select.value = o.value;
        select.dispatchEvent(new Event("input", { bubbles: true }));
        select.dispatchEvent(new Event("change", { bubbles: true }));
      }
      close();
    };
    const open = () => {
      if (list || locked()) return;
      list = document.createElement("div");
      list.className = "select-list";
      list.id = id;
      list.setAttribute("role", "listbox");
      list.addEventListener("mousedown", (e) => e.preventDefault());  // the select keeps focus
      Array.from(select.options).forEach((o, i) => {
        const it = document.createElement("div");
        it.id = `${id}-${i}`;
        it.className = "select-item";
        it.setAttribute("role", "option");
        it.setAttribute("aria-selected", o.selected ? "true" : "false");
        if (o.disabled) it.setAttribute("aria-disabled", "true");
        it.innerHTML = `<span class="select-item-mark" aria-hidden="true">${markOf(o.value)}</span>`;
        const text = document.createElement("span");
        text.textContent = o.textContent;
        it.appendChild(text);
        it.addEventListener("click", () => choose(i));
        it.addEventListener("mousemove", () => { if (active !== i) move(i); });
        list.appendChild(it);
      });
      box.appendChild(list);
      const r = select.getBoundingClientRect(), below = window.innerHeight - r.bottom;
      if (below < Math.min(list.scrollHeight, 288) + 8 && r.top > below) list.classList.add("above");
      select.setAttribute("aria-expanded", "true");
      move(Math.max(0, select.selectedIndex));
    };
    select.setAttribute("aria-haspopup", "listbox");
    select.setAttribute("aria-controls", id);
    select.setAttribute("aria-expanded", "false");
    select.addEventListener("mousedown", (e) => {
      if (e.button !== 0 || locked()) return;
      e.preventDefault();
      select.focus();
      if (list) close(); else open();
    });
    select.addEventListener("blur", close);
    select.addEventListener("keydown", (e) => {
      if (!list) {
        if (e.key === " " || e.key === "F4" || (e.altKey && (e.key === "ArrowDown" || e.key === "ArrowUp"))) {
          e.preventDefault();
          open();
        }
        return;
      }
      const keys = { ArrowDown: active + 1, ArrowUp: active - 1, Home: 0, End: items().length - 1,
                     PageDown: active + 8, PageUp: active - 8 };
      if (e.key in keys) { e.preventDefault(); move(keys[e.key]); }
      else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(active); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
      else if (e.key === "Tab") close();
      else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
        // Typing jumps to the option that starts with the letters typed.
        e.preventDefault();
        typed = (Date.now() - typedAt < 700 ? typed : "") + e.key.toLowerCase();
        typedAt = Date.now();
        const all = items(), fold = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
        const start = typed.length > 1 ? active : active + 1;
        for (let k = 0; k < all.length; k++) {
          const j = (start + k) % all.length;
          if (fold(all[j].textContent.trim()).startsWith(fold(typed))) { move(j); break; }
        }
      }
    });
  }

  /* ---------------------------------------------------------- date and time pickers */
  // Inputs with data-picker="date|time|datetime" keep an ISO value for the server (2026-12-21, 14:30)
  // and show it in the technician's format (Preferences → Date and time, read from <body data-*>).
  // Each gets a "Today"/"Now" button; a [data-now-group] (date + time side by side) gets one for both.
  function pickerOptions(kind) {
    const b = document.body.dataset, pt = document.documentElement.lang.startsWith("pt");
    const base = (pt && window.flatpickr.l10ns.pt) || window.flatpickr.l10ns.default;
    const locale = Object.assign({}, base, { firstDayOfWeek: +(b.weekStart || 1) });
    const common = { altInput: true, allowInput: true, disableMobile: true, locale, time_24hr: b.time24 !== "0",
                     minuteIncrement: 1, altInputClass: "input" };
    if (kind === "time") return Object.assign(common, { enableTime: true, noCalendar: true, dateFormat: "H:i", altFormat: b.timeFormat || "H:i" });
    if (kind === "datetime") return Object.assign(common, { enableTime: true, dateFormat: "Y-m-d\\TH:i",
                                                             altFormat: (b.dateFormat || "d/m/Y") + " " + (b.timeFormat || "H:i") });
    return Object.assign(common, { dateFormat: "Y-m-d", altFormat: b.dateFormat || "d/m/Y" });
  }
  function placeholderFor(fmt) {
    const y = document.body.dataset.yearLetters || "yyyy";
    const map = { d: "dd", m: "mm", Y: y, H: "hh", h: "hh", i: "mm", K: "AM" };
    return fmt.split("").map((c) => map[c] || c).join("");
  }
  function nowButton(label, inputs) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-outline h-9 shrink-0 px-3";
    btn.textContent = label;
    btn.addEventListener("click", () => {
      const now = new Date();
      inputs.forEach((i) => i._flatpickr && i._flatpickr.setDate(now, true));
    });
    return btn;
  }
  function setupPickers(scope) {
    if (!window.flatpickr) return;
    const b = document.body.dataset;
    $$("input[data-picker]", scope).forEach((input) => {
      if (input._flatpickr) return;
      const kind = input.dataset.picker, opts = pickerOptions(kind);
      const fp = window.flatpickr(input, opts);
      const alt = fp.altInput;
      if (alt) {
        // The visible box takes the field's id, so its <label> still points at it.
        const id = input.id;
        input.id = id + "-value";
        alt.id = id;
        alt.placeholder = placeholderFor(opts.altFormat);
        if (input.getAttribute("aria-invalid")) alt.setAttribute("aria-invalid", "true");
        if (input.className) alt.className = "input " + input.className;
        alt.setAttribute("autocomplete", "off");
      }
      if (input.hasAttribute("data-no-now") || input.closest("[data-now-group]")) return;
      const row = document.createElement("div");
      row.className = "flex items-start gap-2";
      (alt || input).before(row);
      row.append(alt || input, nowButton(kind === "date" ? b.todayLabel : b.nowLabel, [input]));
    });
    $$("[data-now-group]", scope).forEach((g) => {
      const slot = $("[data-now-slot]", g);
      if (!slot || slot.childElementCount) return;
      slot.append(nowButton(b.nowLabel, $$("input[data-picker]", g)));
    });
  }

  /* ---------------------------------------------------------- reminder times */
  // "Tomorrow 08:00" and the other quick choices fill in the date and time field.
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-due-value]");
    if (!b) return;
    const box = b.closest("[data-due]"), input = $("input", box);
    if (input._flatpickr) input._flatpickr.setDate(b.dataset.dueValue, true, "Y-m-d\\TH:i");
    else input.value = b.dataset.dueValue;
    $$("[data-due-value]", box).forEach((o) => o.classList.toggle("chip-on", o === b));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
  document.addEventListener("input", (ev) => {
    const box = ev.target.closest("[data-due]");
    if (box) $$("[data-due-value]", box).forEach((o) => o.classList.remove("chip-on"));
  });

  /* ---------------------------------------------------------- inline formsets (phones, e-mails, links) */
  document.addEventListener("click", (ev) => {
    const add = ev.target.closest("[data-formset-add]");
    if (!add) return;
    const prefix = add.dataset.formsetAdd;
    const total = document.getElementById(`id_${prefix}-TOTAL_FORMS`);
    const tpl = document.getElementById(`${prefix}-empty`);
    const rows = document.getElementById(`${prefix}-rows`);
    const typed = (row) => $$("input[type=text], input[type=tel], input[type=email], input[type=url]", row);
    // One empty row at a time: while a row is still blank, the button takes you to it instead of adding another.
    const blank = Array.from(rows.children).find((row) => {
      const inputs = typed(row);
      return inputs.length && inputs.every((i) => !i.value.trim());
    });
    if (blank) return typed(blank)[0].focus();
    rows.insertAdjacentHTML("beforeend", tpl.innerHTML.replace(/__prefix__/g, total.value));
    total.value = Number(total.value) + 1;
    const first = typed(rows.lastElementChild)[0];
    if (first) first.focus();
  });

  /* ---------------------------------------------------------- confirm before a final result */
  // Forms with data-confirm-final ask before submitting a result that closes the ticket.
  document.addEventListener("submit", async (ev) => {
    const form = ev.target;
    if (!form.matches("[data-confirm-final]") || form.dataset.confirmed) return;
    const select = form.querySelector("select[name=status]");
    const finals = form.dataset.confirmFinal.split(",");
    const wasFinal = form.dataset.currentStatus && finals.includes(form.dataset.currentStatus);
    if (!select || !finals.includes(select.value) || wasFinal) return;
    ev.preventDefault();
    const label = select.options[select.selectedIndex].text;
    const msg = root.lang === "pt"
      ? `"${label}" é um resultado final: o ticket fica fechado e só de leitura. Trabalho futuro vai num ticket novo ligado a este. Continuar?`
      : `"${label}" is a final result: the ticket closes and becomes read-only. Later work goes in a new ticket linked to this one. Continue?`;
    if (await window.noesisConfirm(msg, root.lang === "pt" ? "Fechar ticket" : "Close ticket")) {
      form.dataset.confirmed = "1";
      form.requestSubmit ? form.requestSubmit(ev.submitter) : form.submit();
    }
  });
  // Plain confirm for destructive buttons: <button data-confirm="…">
  document.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("[data-confirm]");
    if (!btn || btn.dataset.confirmed) return;
    ev.preventDefault();
    if (await window.noesisConfirm(btn.dataset.confirm, btn.textContent.trim())) {
      btn.dataset.confirmed = "1";
      btn.click();
      delete btn.dataset.confirmed;
    }
  });

  /* ---------------------------------------------------------- selects that save on change */
  document.addEventListener("change", (ev) => {
    const sel = ev.target.closest && ev.target.closest("select[data-autosubmit]");
    if (sel && sel.form) sel.form.requestSubmit ? sel.form.requestSubmit() : sel.form.submit();
  });

  /* ---------------------------------------------------------- top-bar search */
  // Results drop down as you type. Arrows pick one, Enter opens it (or the search page), Escape closes.
  // "/" anywhere outside a field jumps to the search box.
  (function setupSearch() {
    const form = $("[data-search]");
    if (!form) return;
    const input = $("input[name=q]", form), pop = $("#search-pop", form);
    let active = -1;
    const hits = () => $$(".search-hit, .search-all", pop);
    const pick = (i) => {
      const list = hits();
      active = list.length ? Math.max(-1, Math.min(i, list.length - 1)) : -1;
      list.forEach((a, n) => a.setAttribute("aria-selected", n === active ? "true" : "false"));
      if (active >= 0) {
        input.setAttribute("aria-activedescendant", list[active].id);
        list[active].scrollIntoView({ block: "nearest" });
      } else input.removeAttribute("aria-activedescendant");
    };
    const show = (on) => {
      pop.hidden = !on;
      input.setAttribute("aria-expanded", on ? "true" : "false");
      if (!on) pick(-1);
    };
    document.body.addEventListener("htmx:afterSwap", (ev) => {
      if (ev.target !== pop) return;
      hits().forEach((a, n) => { a.id = "search-hit-" + n; a.setAttribute("role", "option"); a.tabIndex = -1; });
      show(input.value.trim() !== "" && pop.innerHTML.trim() !== "");
      pick(-1);
    });
    input.addEventListener("input", () => { if (!input.value.trim()) { pop.innerHTML = ""; show(false); } });
    input.addEventListener("focus", () => { if (input.value.trim() && pop.innerHTML.trim()) show(true); });
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        if (pop.hidden) return;
        ev.preventDefault();
        pick(active + (ev.key === "ArrowDown" ? 1 : -1));
      } else if (ev.key === "Enter" && !pop.hidden && active >= 0) {
        ev.preventDefault();
        hits()[active].click();
      } else if (ev.key === "Escape" && !pop.hidden) {
        ev.preventDefault();
        show(false);
      }
    });
    document.addEventListener("click", (ev) => { if (!form.contains(ev.target)) show(false); });
    document.addEventListener("keydown", (ev) => {
      if (ev.key !== "/" || ev.ctrlKey || ev.metaKey || ev.altKey) return;
      if (ev.target.closest && ev.target.closest("input, textarea, select, [contenteditable=true]")) return;
      ev.preventDefault();
      input.focus();
      input.select();
    });
  })();


  /* ---------------------------------------------------------- profile photo crop */
  // Preferences: a chosen photo opens in a square crop (the avatar's shape). Drag to move, zoom with
  // the slider, the wheel or +/-; "Use this photo" puts a 512 px square in the file input, and the
  // preview shows it as the round avatar. The file's name is never shown.
  (function setupAvatarCrop() {
    const box = $("[data-avatar]");
    const dialog = $("[data-crop]");
    if (!box || !dialog) return;
    const input = $("[data-avatar-input]", box), preview = $("[data-avatar-preview]", box);
    const stage = $("[data-crop-stage]", dialog), img = $("[data-crop-img]", dialog), range = $("[data-crop-range]", dialog);
    const SIZE = 512;
    let st = null, chosen = null;  // st: {w, h, base, zoom, x, y}; x/y = image offset in stage pixels

    // Measured while the dialog is open: once it closes the stage is hidden and measures 0.
    function stageSize() { return stage.clientWidth || (st && st.S) || 0; }
    function clamp() {
      const S = stageSize(), k = st.base * st.zoom;
      st.x = Math.min(0, Math.max(S - st.w * k, st.x));
      st.y = Math.min(0, Math.max(S - st.h * k, st.y));
    }
    function draw() {
      clamp();
      img.style.transform = `translate(${st.x}px, ${st.y}px) scale(${st.base * st.zoom})`;
    }
    function zoomTo(z, cx, cy) {
      const S = stageSize();
      cx = cx ?? S / 2; cy = cy ?? S / 2;
      const k0 = st.base * st.zoom;
      st.zoom = Math.min(4, Math.max(1, z));
      const k1 = st.base * st.zoom;
      st.x = cx - (cx - st.x) * (k1 / k0);
      st.y = cy - (cy - st.y) * (k1 / k0);
      range.value = st.zoom;
      draw();
    }
    function reset() { input.value = ""; chosen = null; }

    input.addEventListener("change", () => {
      const file = input.files && input.files[0];
      if (!file || chosen === file) return;
      const url = URL.createObjectURL(file);
      img.onload = () => {
        dialog.returnValue = "";
        dialog.showModal();
        const S = stageSize();
        st = { w: img.naturalWidth, h: img.naturalHeight, zoom: 1, x: 0, y: 0 };
        st.S = S;
        st.base = Math.max(S / st.w, S / st.h);
        st.x = (S - st.w * st.base) / 2;
        st.y = (S - st.h * st.base) / 2;
        range.value = 1;
        draw();
        stage.focus();
      };
      img.onerror = () => { reset(); URL.revokeObjectURL(url); };
      img.src = url;
    });

    let drag = null;
    stage.addEventListener("pointerdown", (ev) => { drag = { x: ev.clientX - st.x, y: ev.clientY - st.y }; stage.setPointerCapture(ev.pointerId); });
    stage.addEventListener("pointermove", (ev) => { if (!drag) return; st.x = ev.clientX - drag.x; st.y = ev.clientY - drag.y; draw(); });
    stage.addEventListener("pointerup", () => { drag = null; });
    stage.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const r = stage.getBoundingClientRect();
      zoomTo(st.zoom * (ev.deltaY < 0 ? 1.08 : 1 / 1.08), ev.clientX - r.left, ev.clientY - r.top);
    }, { passive: false });
    stage.addEventListener("keydown", (ev) => {
      const step = ev.shiftKey ? 20 : 5;
      const moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
      if (moves[ev.key]) { ev.preventDefault(); st.x += moves[ev.key][0]; st.y += moves[ev.key][1]; draw(); }
      if (ev.key === "+" || ev.key === "=") zoomTo(st.zoom * 1.1);
      if (ev.key === "-") zoomTo(st.zoom / 1.1);
    });
    range.addEventListener("input", () => zoomTo(+range.value));
    $$("[data-crop-zoom]", dialog).forEach((b) => b.addEventListener("click", () => zoomTo(st.zoom * (b.dataset.cropZoom === "1" ? 1.15 : 1 / 1.15))));
    $("[data-crop-ok]", dialog).addEventListener("click", () => dialog.close("ok"));
    $("[data-crop-cancel]", dialog).addEventListener("click", () => dialog.close("cancel"));

    dialog.addEventListener("close", () => {
      if (dialog.returnValue !== "ok" || !st) { URL.revokeObjectURL(img.src); reset(); return; }
      // The visible square, in the photo's own pixels, kept inside the photo: a source square
      // even a fraction of a pixel outside it draws nothing in some browsers.
      const k = st.base * st.zoom, S = stageSize();
      const side = Math.min(S / k, st.w, st.h);
      const sx = Math.max(0, Math.min(st.w - side, -st.x / k));
      const sy = Math.max(0, Math.min(st.h - side, -st.y / k));
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = SIZE;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, SIZE, SIZE);
      ctx.drawImage(img, sx, sy, side, side, 0, 0, SIZE, SIZE);
      URL.revokeObjectURL(img.src);
      canvas.toBlob((blob) => {
        if (!blob) { reset(); return; }
        const file = new File([blob], "avatar.webp", { type: blob.type || "image/webp" });
        const dt = new DataTransfer();
        dt.items.add(file);
        chosen = file;
        input.files = dt.files;
        const clear = $("[data-avatar-clear]", box);
        if (clear) clear.checked = false;
        const pic = document.createElement("img");
        pic.className = "h-16 w-16 rounded-full object-cover";
        pic.alt = "";
        pic.src = URL.createObjectURL(blob);
        preview.replaceChildren(pic);
        const note = $("[data-avatar-note]", box);
        if (note) note.classList.remove("hidden");
      }, "image/webp", 0.92);
    });
  })();

  /* ---------------------------------------------------------- boot */
  function boot(scope) {
    $$("[data-md-editor]", scope).forEach(setupEditor);
    setupTasks(scope);
    setupPickers(scope);
    setupIconSelects(scope);
    applyShowIf();
  }
  document.addEventListener("DOMContentLoaded", () => {
    boot(document);
    $$("[data-picker-group]").forEach((g) => {
      const id = document.getElementById(g.dataset.idField);
      if (id && id.value) setLinked(g, id.value);
    });
  });
  document.addEventListener("htmx:afterSettle", (ev) => boot(ev.target));
})();
