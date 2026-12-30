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
    root.classList.toggle("dark", mode === "dark" || mode === "amoled" || root.dataset.theme === "hacker" ||
                                  (mode === "system" && prefersDark.matches));
    root.classList.toggle("amoled", mode === "amoled");
  }
  document.addEventListener("change", (ev) => {
    const input = ev.target;
    if (!input.closest("[data-appearance]") || input.type !== "radio") return;
    if (input.name === "theme") { root.dataset.theme = input.value; applyMode(); }  // Hacker is always dark
    if (input.name === "color_mode") { root.dataset.mode = input.value; applyMode(); }
    post("/preferences/appearance/", { theme: root.dataset.theme, color_mode: root.dataset.mode });
  });
  prefersDark.addEventListener("change", () => { if (root.dataset.mode === "system") applyMode(); });

  /* ---------------------------------------------------------- sidebar (a drawer on a phone) */
  const narrow = window.matchMedia("(max-width: 767px)");
  function setSidebar(open) {
    const sb = $("#sidebar");
    if (!sb) return;
    root.classList.toggle("sidebar-open", open);
    $$("[data-toggle-sidebar]").forEach((b) => b.setAttribute("aria-expanded", String(open)));
    if (narrow.matches) sb.inert = !open;
    if (open) setTimeout(() => $("[data-close-sidebar]", sb)?.focus({ preventScroll: true }), 50);
  }
  const syncSidebar = () => { const sb = $("#sidebar"); if (sb) sb.inert = narrow.matches && !root.classList.contains("sidebar-open"); if (!narrow.matches) root.classList.remove("sidebar-open"); };
  syncSidebar();
  narrow.addEventListener("change", syncSidebar);
  document.addEventListener("click", (ev) => {
    if (ev.target.closest("[data-toggle-sidebar]")) setSidebar(!root.classList.contains("sidebar-open"));
    else if (ev.target.closest("[data-close-sidebar]")) { setSidebar(false); $("[data-toggle-sidebar]")?.focus(); }
    else if (root.classList.contains("sidebar-open") && ev.target.closest("#sidebar a[href]")) setSidebar(false);
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && root.classList.contains("sidebar-open")) { setSidebar(false); $("[data-toggle-sidebar]")?.focus(); }
  });
  // Swipe: from the left edge to open, to the left to close.
  let swipe = null;
  document.addEventListener("touchstart", (ev) => {
    if (!narrow.matches || ev.touches.length !== 1) return;
    const t = ev.touches[0], open = root.classList.contains("sidebar-open");
    if (open || t.clientX < 24) swipe = { x: t.clientX, y: t.clientY, open };
  }, { passive: true });
  document.addEventListener("touchend", (ev) => {
    if (!swipe) return;
    const t = ev.changedTouches[0], dx = t.clientX - swipe.x, dy = Math.abs(t.clientY - swipe.y);
    if (dy < 60 && Math.abs(dx) > 60) { if (!swipe.open && dx > 0) setSidebar(true); else if (swipe.open && dx < 0) setSidebar(false); }
    swipe = null;
  }, { passive: true });
  window.addEventListener("pageshow", () => setSidebar(false));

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

  /* ---------------------------------------------------------- keyboard shortcuts */
  // A key press as "mod+shift+8": mod is Ctrl (⌘ on a Mac). Digits and punctuation are read by their place on
  // the keyboard, so Ctrl+Shift+8 works whatever Shift+8 types on the layout. Alt is never used: on Portuguese
  // keyboards AltGr (Ctrl+Alt) types @, [, ] and €.
  const CODES = { Period: ".", Slash: "/", Enter: "enter" };
  function combo(ev) {
    if (ev.altKey) return "";
    const digit = /^Digit(\d)$/.exec(ev.code || "");
    const key = digit ? digit[1] : CODES[ev.code] || (ev.key.length === 1 ? ev.key.toLowerCase() : ev.key.toLowerCase());
    return [(isMac ? ev.metaKey : ev.ctrlKey) && "mod", ev.shiftKey && key.length === 1 && /[a-z0-9.]/.test(key) && "shift", key]
      .filter(Boolean).join("+");
  }
  // The same names as the toolbar's data-md-cmd, plus save and view.
  const EDITOR_KEYS = {
    "mod+b": "bold", "mod+i": "italic", "mod+shift+x": "strike", "mod+e": "code", "mod+k": "link",
    "mod+shift+1": "h1", "mod+shift+2": "h2", "mod+shift+3": "h3",
    "mod+shift+8": "bullets", "mod+shift+7": "numbers", "mod+shift+9": "tasks", "mod+shift+.": "quote",
    "mod+enter": "save", "mod+.": "view",
  };
  // Shown as keys: "Mod+Shift+8" → Ctrl Shift 8 (⌘ ⇧ 8 on a Mac). "G P" is G, then P. " / " separates choices.
  const KEY_NAMES = isMac ? { Mod: "⌘", Shift: "⇧", Enter: "↩", Esc: "Esc" } : { Mod: "Ctrl", Shift: "Shift", Enter: "Enter", Esc: "Esc" };
  function keysHtml(spec) {
    const k = (name) => `<kbd>${(KEY_NAMES[name] || name).replace(/[<&]/g, "")}</kbd>`;
    return spec.split(" / ").map((choice) => choice.split(" ").map((step) => step.split("+").map(k).join(""))
      .join(`<span class="keys-then">${PT ? "depois" : "then"}</span>`)).join(`<span class="keys-or">${PT ? "ou" : "or"}</span>`);
  }
  function drawKeys(scope) {
    $$("[data-keys-show]", scope).forEach((el) => { el.innerHTML = keysHtml(el.dataset.keysShow); el.classList.add("keys"); });
  }

  /* Hints: a label and its shortcut when the pointer rests on a button (or the keyboard reaches it). */
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.setAttribute("role", "tooltip");
  tip.id = "tip";
  let tipFor = null, tipTimer = 0;
  function tipText(el) {
    if (el.hasAttribute("title")) {  // the browser's own hint would show as well: keep the text here instead
      el.dataset.tip = el.getAttribute("title");
      el.removeAttribute("title");
      if (!el.textContent.trim() && !el.hasAttribute("aria-label")) el.setAttribute("aria-label", el.dataset.tip);
    }
    return el.dataset.tip || "";
  }
  function showTip(el) {
    const text = tipText(el), keys = el.dataset.keys;
    if (!text && !keys) return;
    tip.innerHTML = "";
    if (text) tip.append(Object.assign(document.createElement("span"), { textContent: text }));
    if (keys) tip.insertAdjacentHTML("beforeend", `<span class="keys">${keysHtml(keys)}</span>`);
    if (!tip.isConnected) document.body.appendChild(tip);
    tip.classList.add("is-on");
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    const below = r.bottom + 8 + h < innerHeight;
    tip.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + "px";
    tip.style.top = (below ? r.bottom + 8 : r.top - 8 - h) + "px";
    tipFor = el;
    el.setAttribute("aria-describedby", "tip");
  }
  function hideTip() {
    clearTimeout(tipTimer);
    tip.classList.remove("is-on");
    if (tipFor) tipFor.removeAttribute("aria-describedby");
    tipFor = null;
  }
  const HINTED = "[title], [data-tip], [data-keys]";
  document.addEventListener("pointerover", (ev) => {
    if (ev.pointerType === "touch") return;
    const el = ev.target.closest && ev.target.closest(HINTED);
    if (el === tipFor) return;
    hideTip();
    if (!el || el.closest(".cm-editor")) return;
    tipText(el);  // at once, so the browser never shows its own
    tipTimer = setTimeout(() => showTip(el), 450);
  });
  document.addEventListener("pointerout", (ev) => {
    if (tipFor || tipTimer) {
      const to = ev.relatedTarget && ev.relatedTarget.closest && ev.relatedTarget.closest(HINTED);
      if (!to || to !== (tipFor || ev.target.closest(HINTED))) hideTip();
    }
  });
  document.addEventListener("focusin", (ev) => {
    hideTip();
    const el = ev.target.closest && ev.target.closest(HINTED);
    if (el && el.matches(":focus-visible") && !el.matches("input, textarea, select")) showTip(el);
  });
  ["pointerdown", "scroll", "keydown"].forEach((t) => document.addEventListener(t, hideTip, true));
  window.addEventListener("blur", hideTip);

  /* Shortcuts around the app: / or Ctrl+K search, N a new ticket, G then a letter goes somewhere, ? lists them. */
  const GO = { p: "/", a: "/tickets/", b: "/kb/", l: "/reminders/", c: "/contacts/", i: "/inventory/", s: "/preferences/" };
  let goAt = 0;
  const typing = (el) => el && el.closest && el.closest("input, textarea, select, [contenteditable=true], .cm-content");
  document.addEventListener("keydown", (ev) => {
    if (ev.defaultPrevented || ev.isComposing) return;
    const c = combo(ev);
    if (c === "mod+k") {  // from anywhere but a text editor, where it makes a link
      const search = $("[data-search] input");
      if (search) { ev.preventDefault(); search.focus(); search.select(); }
      return;
    }
    if (ev.ctrlKey || ev.metaKey || ev.altKey || typing(ev.target) || $("dialog[open]")) return;
    if (ev.key === "?") { ev.preventDefault(); openShortcuts(); return; }
    const key = ev.key.toLowerCase();
    if (goAt && Date.now() - goAt < 1200 && GO[key]) { goAt = 0; ev.preventDefault(); location.assign(GO[key]); return; }
    goAt = key === "g" ? Date.now() : 0;
    if (key === "n" && !ev.shiftKey) {
      const add = $("[data-new-ticket]");
      if (add) { ev.preventDefault(); add.click(); }
    }
  });
  function openShortcuts() {
    const d = $("[data-shortcuts]");
    if (!d) return;
    drawKeys(d);
    d.showModal();
  }
  document.addEventListener("click", (ev) => {
    if (ev.target.closest("[data-shortcuts-open]")) {
      ev.preventDefault();
      $$("details[data-menu][open]").forEach((m) => { m.open = false; });
      openShortcuts();
    } else if (ev.target.matches("dialog[data-shortcuts]") || ev.target.closest("[data-shortcuts] [data-close]")) {
      $("[data-shortcuts]").close();
    }
  });
  const PT = root.lang === "pt";
  const SAMPLE = PT
    ? { bold: "texto em negrito", italic: "texto em itálico", strike: "texto riscado", code: "código", link: "texto do link" }
    : { bold: "bold text", italic: "italic text", strike: "struck text", code: "code", link: "link text" };

  // Replace part of a textarea the way typing does, so the browser's undo (Ctrl+Z) still works.
  // The Markdown view's editor has the same calls as a textarea, plus replace(): the commands below work on both.
  function replaceRange(ta, start, end, text, selStart, selEnd) {
    if (ta.replace) return ta.replace(start, end, text, selStart, selEnd);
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

  function heading(ta, level) {
    const { s, e, lines } = selectedLines(ta);
    const m = lines[0].match(/^\s*(#{1,6}) /), now = m ? m[1].length : 0;
    const next = level ? (now === level ? 0 : level) : (now >= 3 ? 0 : now + 1);
    const out = lines.map((l) => {
      const body = l.replace(/^(\s*)#{1,6} /, "$1");
      if (!body.trim() && lines.length > 1) return l;
      const indent = body.match(/^\s*/)[0], rest = body.slice(indent.length).replace(MARKER, "");
      return next ? indent + "#".repeat(next) + " " + rest : indent + rest;
    });
    const text = out.join("\n");
    if (lines.length > 1) return replaceRange(ta, s, e, text, s, s + text.length);
    const fromEnd = e - ta.selectionEnd;  // the cursor stays where it was in the words
    replaceRange(ta, s, e, text, Math.max(s, s + text.length - fromEnd));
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

  const escHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  // Rich text pasted from a web page, Word or an e-mail becomes Markdown.
  function htmlToMarkdown(html) {
    if (!window.TurndownService) return "";
    return new TurndownService({ headingStyle: "atx", codeBlockStyle: "fenced", bulletListMarker: "-" })
      .remove(["script", "style", "meta"]).turndown(html);
  }

  // The live editor (static/build/live-editor.js) is loaded the first time a Markdown view opens.
  let liveLoading = null;
  function loadLive(src) {
    if (window.NoesisLive) return Promise.resolve(window.NoesisLive);
    liveLoading = liveLoading || new Promise((resolve, reject) => {
      const el = document.createElement("script");
      el.src = src;
      el.onload = () => resolve(window.NoesisLive);
      el.onerror = () => { liveLoading = null; reject(new Error("live editor")); };
      document.head.appendChild(el);
    });
    return liveLoading;
  }

  async function uploadInto(editor, files) {
    const status = $("[data-md-status]", editor), max = Number(editor.dataset.maxBytes || 0);
    for (const file of files) {
      if (max && file.size > max) {  // too big: said at once, instead of after sending it
        status.textContent = (editor.dataset.tooBig || "").replace("{name}", file.name);
        continue;
      }
      status.textContent = (PT ? "A enviar " : "Uploading ") + file.name + "…";
      const fd = new FormData();
      fd.append("file", file, file.name || "pasted.png");
      try {
        const res = await post("/files/upload/", fd);
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || res.statusText);
        const label = data.name.replace(/[\[\]]/g, "");
        insertAtCursor(editor._target(), (data.is_image ? `![${label}](${data.url})` : `[${label}](${data.url})`) + "\n");
        status.textContent = "";
      } catch (err) {
        status.textContent = err.message;
      }
    }
  }

  function setupEditor(editor) {
    if (editor.dataset.ready) return;
    editor.dataset.ready = "1";
    const ta = $("textarea", editor), host = $("[data-md-live]", editor);
    const tools = $$(".md-tool", editor), picker = $("[data-md-file]", editor);
    const pop = $("[data-md-mention]", editor), popInput = $("input", pop), mentionBtn = $("[data-md-cmd=mention]", editor);
    const status = $("[data-md-status]", editor);
    if (isMac) tools.forEach((b) => { b.title = b.title.replace("Ctrl+", "⌘"); });

    /* The two views. Plain text is the Markdown itself, marks and all. Markdown shows it as it will look,
       with the marks of the line being typed in. The textarea is what the form sends: the Markdown view
       writes to it on every change. */
    let mode = "plain", live = null, syncing = false;
    const isRich = () => mode === "rich";
    const target = () => (isRich() && live ? live : ta);
    editor._rich = isRich;
    editor._target = target;
    editor._insertMarkdown = (md) => insertAtCursor(target(), md);

    const submit = () => {
      if (!ta.form) return;
      ta.form.requestSubmit ? ta.form.requestSubmit() : ta.form.submit();
    };
    async function ensureLive() {
      if (live) return live;
      const lib = await loadLive(editor.dataset.liveSrc);
      live = lib.create(host, {
        doc: ta.value,
        placeholder: ta.placeholder,
        label: ($("label", editor) || {}).textContent || "",
        onChange(text) {
          syncing = true;
          ta.value = text;
          ta.dispatchEvent(new Event("input", { bubbles: true }));
          syncing = false;
        },
        onFiles: (files) => uploadInto(editor, files),
        htmlToMarkdown,
        keys: [],  // the editor's own shortcuts are read before the view sees them: see EDITOR_KEYS
      });
      return live;
    }

    async function setMode(next, focus) {
      if (next === mode) return;
      const from = target(), a = from.selectionStart, b = from.selectionEnd;
      const height = (isRich() ? host : ta).offsetHeight;
      if (next === "rich") {
        try { await ensureLive(); } catch (e) { status.textContent = PT ? "Não foi possível abrir a vista Markdown." : "The Markdown view couldn't open."; return; }
        live.value = ta.value;
      }
      mode = next;
      try { localStorage.setItem("noesis-md-view", next); } catch (e) { /* private mode */ }
      $$("[data-md-view]", editor).forEach((t) => { t.checked = next === "rich"; });
      closeMention(false);
      ta.classList.toggle("is-hidden", isRich());
      host.classList.toggle("is-hidden", !isRich());
      if (height) (isRich() ? host : ta).style.height = height + "px";  // same size in both views
      if (!focus) return;
      const to = target();
      to.focus();
      if (to.select && to !== ta) to.select(a, b); else ta.setSelectionRange(a, b);
    }
    $$("[data-md-view]", editor).forEach((sw) => sw.addEventListener("change", () => {
      const want = sw.checked ? "rich" : "plain";
      setMode(want, true).then(() => { sw.checked = isRich(); });  // stays put if the Markdown view can't open
    }));

    // Text changed by something else (reused text, a reply filled in by the page): show it in the Markdown view too.
    ta.addEventListener("input", () => { if (live && !syncing) live.value = ta.value; });
    // A required field left empty: the browser can't point at a hidden textarea, so show it.
    ta.addEventListener("invalid", () => { if (isRich()) setMode("plain", true); });

    const run = (cmd) => {
      if (cmd === "mention") return pop.classList.contains("is-hidden") ? openMention() : closeMention(true);
      if (cmd === "attach") return picker.click();
      const t = target();
      if (cmd === "bold") wrap(t, "**", "**", SAMPLE.bold);
      else if (cmd === "italic") wrap(t, "_", "_", SAMPLE.italic);
      else if (cmd === "strike") wrap(t, "~~", "~~", SAMPLE.strike);
      else if (cmd === "heading") heading(t);
      else if (/^h[1-3]$/.test(cmd)) heading(t, +cmd[1]);
      else if (cmd === "code") code(t);
      else if (cmd === "link") link(t);
      else if (cmd === "rule") insertAtCursor(t, (t.value.slice(0, t.selectionStart).match(/(^|\n)$/) ? "" : "\n") + "---\n");
      else if (LINE_KINDS[cmd]) toggleLines(t, cmd);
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

    /* Refer to a ticket or an article: search, then insert #T-0001 or a link where the cursor was. */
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
      if (focusText) target().focus();
    }
    const options = () => $$("[data-mention], [data-mention-article]", pop);
    pop.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-mention], [data-mention-article]");
      if (!b) return;
      closeMention(true);
      const t = target();
      if (b.dataset.mention) return mention(t, b.dataset.mention);
      const title = (b.dataset.title || "").replace(/[\[\]]/g, "");
      const s = t.selectionStart, before = t.value[s - 1], after = t.value[t.selectionEnd];
      insertAtCursor(t, (s > 0 && before && !/\s/.test(before) ? " " : "") + `[${title}](${b.dataset.mentionArticle})`
        + (after && /\s/.test(after) ? "" : " "));
    });
    pop.addEventListener("keydown", (ev) => {
      const list = options(), i = list.indexOf(document.activeElement);
      if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); closeMention(true); }
      else if (ev.key === "Enter" && ev.target === popInput) { ev.preventDefault(); if (list[0]) list[0].click(); }
      else if (ev.key === "ArrowDown") { ev.preventDefault(); (list[i + 1] || list[0])?.focus(); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); i <= 0 ? popInput.focus() : list[i - 1].focus(); }
    });
    document.addEventListener("click", (ev) => { if (!pop.contains(ev.target) && !mentionBtn.contains(ev.target)) closeMention(false); });

    /* Shortcuts, in both views. */
    editor.addEventListener("keydown", (ev) => {
      if (ev.isComposing || !ev.target.closest("textarea, .cm-content")) return;
      const cmd = EDITOR_KEYS[combo(ev)];
      if (!cmd) return;
      ev.preventDefault();
      ev.stopPropagation();
      if (cmd === "save") submit();
      else if (cmd === "view") setMode(isRich() ? "plain" : "rich", true);
      else run(cmd);
    }, true);

    /* Plain text view: lists that carry on when Enter is pressed (the Markdown view does it itself). */
    ta.addEventListener("keydown", (ev) => {
      if (ev.isComposing) return;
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
      const md = htmlToMarkdown(ev.clipboardData.getData("text/html"));
      if (md) { ev.preventDefault(); insertAtCursor(ta, md); }
    });

    // The view chosen last time, in every editor.
    let saved = "plain";
    try { saved = localStorage.getItem("noesis-md-view") || "plain"; } catch (e) { /* private mode */ }
    if (saved === "rich") setMode("rich", false);

    editor.addEventListener("dragover", (ev) => { ev.preventDefault(); editor.classList.add("ring-2", "ring-primary/40"); });
    editor.addEventListener("dragleave", () => editor.classList.remove("ring-2", "ring-primary/40"));
    editor.addEventListener("drop", (ev) => {
      editor.classList.remove("ring-2", "ring-primary/40");
      if (ev.defaultPrevented) return;  // the Markdown view took the files already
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
    const editor = item.closest("[data-md-editor]"), t = editor._target ? editor._target() : $("textarea", editor);
    item.closest("details").open = false;
    const before = t.value.slice(0, t.selectionStart);
    insertAtCursor(t, (before && !before.endsWith("\n") ? "\n" : "") + item.dataset.reuseText);
    t.focus();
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
    syncSortPick();
    htmx.trigger(input.form, "submit");
  });

  // The sort picker (components/sort_pick.html): a field and a direction, written to the hidden sort field.
  // Its select changes in the capture phase, so the field is set before the list form sends itself.
  function syncSortPick() {
    const input = document.getElementById("sort-by"), pick = $("[data-sort-pick]");
    if (!input || !pick) return;
    const key = input.value.replace(/^-/, "");
    const select = $("[data-sort-key]", pick);
    if ([...select.options].some((o) => o.value === key) && select.value !== key) {
      select.value = key;
      select.dispatchEvent(new Event("input"));  // its icon list and mark follow
    }
    $("[data-sort-dir]", pick).setAttribute("aria-pressed", input.value.startsWith("-"));
  }
  document.addEventListener("change", (ev) => {
    const select = ev.target.closest("[data-sort-key]");
    const input = select && document.getElementById("sort-by");
    if (!input) return;
    input.value = (select.selectedOptions[0].dataset.first || "") + select.value;
    syncSortPick();
  }, true);
  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-sort-dir]");
    const input = btn && document.getElementById("sort-by");
    if (!input) return;
    input.value = input.value.startsWith("-") ? input.value.slice(1) : "-" + input.value;
    syncSortPick();
    $$("[data-sort-col]").forEach((h) => {
      const c = h.dataset.sortCol;
      h.setAttribute("aria-sort", input.value === c ? "ascending" : input.value === "-" + c ? "descending" : "none");
    });
    input.dispatchEvent(new Event("change", { bubbles: true }));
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
    pickPrimary(rows);
    const first = typed(rows.lastElementChild)[0];
    if (first) first.focus();
  });

  // The first row of a list is its primary one until another is picked.
  function pickPrimary(rows) {
    const live = Array.from(rows.children).filter((r) => !r.classList.contains("is-removed"));
    const radios = live.map((r) => $("input[type=radio]", r)).filter(Boolean);
    if (radios.length && !radios.some((r) => r.checked)) radios[0].checked = true;
  }
  // The bin on a row: a new row just goes; a saved one is marked for removal and can be kept again.
  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-row-remove]");
    if (!btn) return;
    const row = btn.closest("[data-formset-row]"), rows = row.parentElement;
    const del = $("input[name$='-DELETE']", row), saved = $("input[name$='-id']", row);
    if (!saved || !saved.value) {
      $$("input:not([type=hidden]):not([type=radio]), select", row).forEach((i) => { i.value = ""; });
      row.remove();
      pickPrimary(rows);
      return;
    }
    const removing = !row.classList.contains("is-removed");
    row.classList.toggle("is-removed", removing);
    del.checked = removing;
    $(".row-removed-note", row).hidden = !removing;
    $$("input:not([type=hidden]):not([type=checkbox]), select", row).forEach((i) => { if (i.type !== "radio") i.readOnly = removing; });
    const radio = $("input[type=radio]", row);
    if (radio) { radio.disabled = removing; if (removing && radio.checked) { radio.checked = false; pickPrimary(rows); } }
    btn.innerHTML = removing ? `<span>${btn.dataset.keepLabel}</span>` : btn.dataset.removeHtml;
    btn.classList.toggle("text-destructive", !removing);
  });
  document.addEventListener("DOMContentLoaded", () => $$("[data-row-remove]").forEach((b) => { b.dataset.removeHtml = b.innerHTML; }));
  document.addEventListener("pointerdown", (ev) => {  // rows added later
    const b = ev.target.closest && ev.target.closest("[data-row-remove]");
    if (b && !b.dataset.removeHtml) b.dataset.removeHtml = b.innerHTML;
  }, true);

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
  // Forms that ask only for one choice: <form data-confirm-when="kind=solves" data-confirm-text="…">
  document.addEventListener("submit", async (ev) => {
    const form = ev.target;
    if (!form.matches("[data-confirm-when]") || form.dataset.confirmed) return;
    const [name, value] = form.dataset.confirmWhen.split("=");
    if (!form.elements[name] || form.elements[name].value !== value) return;
    ev.preventDefault();
    const label = ev.submitter ? ev.submitter.textContent.trim() : "";
    if (await window.noesisConfirm(form.dataset.confirmText, label)) {
      form.dataset.confirmed = "1";
      form.requestSubmit ? form.requestSubmit(ev.submitter) : form.submit();
      delete form.dataset.confirmed;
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
  (function setupAvatarRemove() {
    const box = $("[data-avatar]"), btn = box && $("[data-avatar-remove]", box);
    if (!btn) return;
    const clear = $("[data-avatar-clear]", box), preview = $("[data-avatar-preview]", box);
    const note = $("[data-avatar-removed]", box), label = $("span", btn), removeText = label.textContent;
    let photo = null;
    const set = (removing) => {
      clear.checked = removing;
      label.textContent = removing ? btn.dataset.undoLabel : removeText;
      note.classList.toggle("hidden", !removing);
      if (removing) {
        photo = Array.from(preview.childNodes);
        preview.replaceChildren($("[data-avatar-initials]", box).content.cloneNode(true));
      } else if (photo) preview.replaceChildren(...photo);
    };
    btn.addEventListener("click", () => set(!clear.checked));
    box.addEventListener("avatar-new", () => {  // a new photo was chosen: it replaces the old one instead
      clear.checked = false;
      label.textContent = removeText;
      note.classList.add("hidden");
      photo = null;
    });
  })();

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
        box.dispatchEvent(new Event("avatar-new"));
        const pic = document.createElement("img");
        pic.className = "avatar-ring h-16 w-16 rounded-full object-cover";
        pic.alt = "";
        pic.src = URL.createObjectURL(blob);
        preview.replaceChildren(pic);
        const note = $("[data-avatar-note]", box);
        if (note) note.classList.remove("hidden");
      }, "image/webp", 0.92);
    });
  })();

  /* ---------------------------------------------------------- code blocks in saved text */
  // ```python blocks get a header with the language and a Copy button.
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text).catch(() => copyOld(text));
    return copyOld(text);
  }
  function copyOld(text) {
    const t = document.createElement("textarea");  // plain http on the network, or a refused clipboard: the old way
    t.value = text;
    t.setAttribute("readonly", "");
    t.style.cssText = "position:fixed;opacity:0";
    document.body.appendChild(t);
    t.select();
    const ok = document.execCommand("copy");
    t.remove();
    return ok ? Promise.resolve() : Promise.reject(new Error("copy"));
  }
  function setupCodeBlocks(scope) {
    $$(".prose-md pre", scope).forEach((pre) => {
      if (pre.parentElement.classList.contains("code-block") || pre.closest(".md-live")) return;
      const box = document.createElement("div");
      box.className = "code-block";
      const head = document.createElement("div");
      head.className = "code-head";
      const lang = document.createElement("span");
      lang.textContent = pre.dataset.lang || (PT ? "Código" : "Code");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "code-copy";
      const label = PT ? "Copiar" : "Copy";
      btn.innerHTML = `<svg class="h-3.5 w-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg><span>${label}</span>`;
      btn.addEventListener("click", () => {
        copyText(pre.innerText.replace(/\n$/, "")).then(
          () => { $("span", btn).textContent = PT ? "Copiado" : "Copied"; },
          () => { $("span", btn).textContent = PT ? "Não copiou" : "Not copied"; });
        setTimeout(() => { $("span", btn).textContent = label; }, 1600);
      });
      head.append(lang, btn);
      pre.replaceWith(box);
      box.append(head, pre);
    });
  }

  // Copy buttons beside phones and e-mails.
  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest && ev.target.closest("[data-copy]");
    if (!btn) return;
    ev.preventDefault();
    ev.stopPropagation();
    const ok = () => {
      btn.classList.add("is-copied");
      const was = btn.getAttribute("title") || btn.dataset.tip || "";
      btn.dataset.tip = PT ? "Copiado" : "Copied";
      if (tipFor === btn) showTip(btn); else showTip(btn);
      setTimeout(() => { btn.classList.remove("is-copied"); btn.dataset.tip = was; hideTip(); }, 1400);
    };
    copyText(btn.dataset.copy).then(ok, () => {});
  });

  const svg = (d) => `<svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const ICON_SVG = {
    prev: svg('<path d="m15 18-6-6 6-6"/>'), next: svg('<path d="m9 18 6-6-6-6"/>'),
    download: svg('<path d="M12 3v12M7 10l5 5 5-5"/><path d="M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>'),
    external: svg('<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>'),
    close: svg('<path d="M18 6 6 18M6 6l12 12"/>'),
    info: svg('<circle cx="12" cy="12" r="9"/><path d="M12 16v-4.5M12 8h.01"/>'),
    grip: svg('<circle cx="9" cy="6" r="1" fill="currentColor"/><circle cx="15" cy="6" r="1" fill="currentColor"/><circle cx="9" cy="12" r="1" fill="currentColor"/><circle cx="15" cy="12" r="1" fill="currentColor"/><circle cx="9" cy="18" r="1" fill="currentColor"/><circle cx="15" cy="18" r="1" fill="currentColor"/>'),
    file: svg('<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z"/><path d="M14 2v5h6"/>'),
  };
  /* ---------------------------------------------------------- "More filters" */
  // The button opens the panel under it (and the panel's own × closes it); the panel's notch points at the button.
  function placeMoreNotch() {
    const btn = document.getElementById("more-toggle"), panel = document.getElementById("more-filters");
    if (!btn || !panel || panel.classList.contains("is-hidden")) return;
    const b = btn.getBoundingClientRect(), p = panel.getBoundingClientRect();
    panel.style.setProperty("--notch-x", Math.max(16, Math.min(p.width - 16, b.left + b.width / 2 - p.left)) + "px");
  }
  document.addEventListener("click", (ev) => {
    if (!ev.target.closest || !ev.target.closest("[data-more-toggle]")) return;
    const btn = document.getElementById("more-toggle"), panel = document.getElementById("more-filters");
    const open = btn.getAttribute("aria-expanded") !== "true";
    btn.setAttribute("aria-expanded", open);
    panel.classList.toggle("is-hidden", !open);
    if (open) { placeMoreNotch(); panel.querySelector("input, select").focus(); } else btn.focus();
  });
  window.addEventListener("resize", placeMoreNotch);
  placeMoreNotch();

  /* ---------------------------------------------------------- chips (several names in one field) */
  // [data-chips="helper"]: Enter, a comma, picking a suggestion or leaving the field turns the typed name into a chip
  // with a hidden input of that name; × or Backspace on an empty field takes one off.
  function addChip(box, name) {
    name = name.replace(/\s+/g, " ").trim().replace(/,$/, "").trim();
    const field = box.closest("[data-chips]"), input = $("[data-chips-input]", box);
    if (!name) return;
    const taken = $$("[data-chip] input", box).some((i) => i.value.toLowerCase() === name.toLowerCase());
    if (!taken) {
      const chip = h("span", { className: "chip-pick" });
      chip.setAttribute("data-chip", "");
      chip.append(document.createTextNode(name), h("input", { type: "hidden", name: field.dataset.chips, value: name }));
      const x = h("button", { type: "button" });
      x.setAttribute("data-chip-remove", "");
      x.setAttribute("aria-label", `${input.dataset.removeLabel}: ${name}`);
      x.innerHTML = ICON_SVG.close.replace('class="h-4 w-4"', 'class="h-3 w-3"');
      chip.append(x);
      box.insertBefore(chip, input);
    }
    input.value = "";
  }
  document.addEventListener("keydown", (ev) => {
    const input = ev.target.closest && ev.target.closest("[data-chips-input]");
    if (!input) return;
    if (ev.key === "Enter" || ev.key === ",") {
      if (!input.value.trim() && ev.key === "Enter") return;
      ev.preventDefault();
      addChip(input.parentElement, input.value);
    } else if (ev.key === "Backspace" && !input.value) {
      const chips = $$("[data-chip]", input.parentElement);
      if (chips.length) chips[chips.length - 1].remove();
    }
  });
  document.addEventListener("input", (ev) => {
    const input = ev.target.closest && ev.target.closest("[data-chips-input]");
    if (!input || !input.list) return;
    // A suggestion picked from the list comes in whole: make it a chip at once.
    if (ev.inputType === "insertReplacementText" || !ev.inputType) {
      if ([...input.list.options].some((o) => o.value === input.value)) addChip(input.parentElement, input.value);
    }
  });
  document.addEventListener("focusout", (ev) => {
    const input = ev.target.closest && ev.target.closest("[data-chips-input]");
    if (input && input.value.trim()) addChip(input.parentElement, input.value);
  });
  document.addEventListener("click", (ev) => {
    const x = ev.target.closest && ev.target.closest("[data-chip-remove]");
    if (x) { const box = x.closest(".chips-box"); x.closest("[data-chip]").remove(); $("[data-chips-input]", box).focus(); return; }
    const box = ev.target.closest && ev.target.closest(".chips-box");
    if (box && ev.target === box) $("[data-chips-input]", box).focus();
  });
  // A form sent with a name still typed keeps it.
  document.addEventListener("submit", (ev) => {
    $$("[data-chips-input]", ev.target).forEach((input) => { if (input.value.trim()) addChip(input.parentElement, input.value); });
  }, true);

  /* ---------------------------------------------------------- forms with a save bar */
  // Preferences: once something is changed, the save bar says so (the theme and light / dark save themselves).
  document.addEventListener("input", markDirty);
  document.addEventListener("change", markDirty);
  function markDirty(ev) {
    const form = ev.target.closest && ev.target.closest("[data-dirty-form]");
    if (!form || ev.target.closest("[name=theme], [name=color_mode]")) return;
    form.classList.add("is-dirty");
    const note = $("[data-dirty-note]", form);
    if (note) note.textContent = note.dataset.dirty;
  }

  /* ---------------------------------------------------------- switches */
  // A two-sided switch (.switch-field): clicking a side's label picks that side (not "the other one").
  document.addEventListener("click", (ev) => {
    const side = ev.target.closest && ev.target.closest("[data-switch-to]");
    if (!side) return;
    const input = side.closest(".switch-field") && side.closest(".switch-field").querySelector(".switch");
    const on = side.dataset.switchTo === "on";
    if (!input || input.disabled || input.checked === on) return;
    input.checked = on;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });

  /* ---------------------------------------------------------- changed since the ticket */
  // The switch before a ticket's form: its own values, or what the contact and device say now.
  // Remembered on this computer.
  const SHOW_KEY = "noesis.changedShow";
  function changedShow(value) {
    if (value === "now") root.dataset.changedShow = "now"; else delete root.dataset.changedShow;
    document.querySelectorAll("input[name=changed-show]").forEach((i) => { i.checked = value === "now"; });
  }
  try { changedShow(localStorage.getItem(SHOW_KEY)); } catch (e) {}
  document.addEventListener("change", (ev) => {
    if (ev.target.name !== "changed-show") return;
    const value = ev.target.checked ? "now" : "orig";
    changedShow(value);
    try { localStorage.setItem(SHOW_KEY, value); } catch (e) {}
  });
  // The clock beside a marked value shows the other one while the pointer rests on it (CSS); a tap or Enter keeps
  // it there until the pointer or the focus leaves.
  document.addEventListener("click", (ev) => {
    const peek = ev.target.closest && ev.target.closest("[data-changed-peek]");
    document.querySelectorAll(".changed.is-peek").forEach((c) => { if (!peek || c !== peek.parentElement) c.classList.remove("is-peek"); });
    if (peek) peek.parentElement.classList.toggle("is-peek");
  });
  document.addEventListener("focusout", (ev) => {
    if (ev.target.matches && ev.target.matches("[data-changed-peek]")) ev.target.parentElement.classList.remove("is-peek");
  });

  /* ---------------------------------------------------------- file viewer */
  // Attached files open here, over the page, instead of in a new tab: <a href="…" data-view data-type="…">,
  // links to stored files inside saved text, and pictures in saved text. Files of one list (the closest
  // [data-view-group], or one text) step with ← and →. A type joins VIEWERS when it turns up in use;
  // anything else shows its name with a download button. Ctrl/⌘-click still opens the file in a tab.
  const EXT_TYPES = {
    pdf: "application/pdf", png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", gif: "image/gif", webp: "image/webp",
    mp4: "video/mp4", webm: "video/webm", mov: "video/quicktime", mp3: "audio/mpeg", ogg: "audio/ogg", wav: "audio/wav", m4a: "audio/mp4",
    txt: "text/plain", log: "text/plain", csv: "text/csv", md: "text/markdown", json: "application/json", xml: "text/xml",
    ini: "text/plain", cfg: "text/plain", conf: "text/plain",
  };
  const fileName = (url) => decodeURIComponent((url.split("?")[0].split("/").pop()) || "");
  const typeOf = (el, url) => el.dataset.type || EXT_TYPES[(fileName(url).split(".").pop() || "").toLowerCase()] || "";
  const isText = (t) => (t.startsWith("text/") && t !== "text/html") || t === "application/json";
  // Word, Excel, PowerPoint…: shown as the PDF the server makes from them (common/previews.py).
  const OFFICE = new Set(["doc", "docx", "docm", "dot", "dotx", "odt", "rtf", "xls", "xlsx", "xlsm", "xlt", "xltx", "ods",
                          "ppt", "pptx", "pptm", "pps", "ppsx", "odp"]);
  const previewOf = (el, url) => {
    if (el.dataset.preview) return el.dataset.preview;
    const m = url.match(/\/files\/a\/(\d+)\//);
    return m && OFFICE.has((fileName(url).split(".").pop() || "").toLowerCase()) ? `/files/a/${m[1]}/preview/` : "";
  };
  const VIEWERS = [
    { test: (t, item) => !!item.preview, show: (url, name, item) => {
        const box = h("div", { className: "viewer-wait" });
        box.innerHTML = `<span class="viewer-spin" aria-hidden="true"></span><p>${PT ? "A preparar a pré-visualização…" : "Preparing the preview…"}</p>`;
        fetch(item.preview + "?check=1", { credentials: "same-origin" }).then((r) => r.ok ? r.json() : { ok: false })
          .then((res) => {
            if (!box.isConnected) return;
            if (res.ok) box.replaceWith(h("iframe", { src: item.preview, title: name, className: "viewer-frame" }));
            else box.replaceWith(noViewer(item, PT ? "Não foi possível preparar a pré-visualização deste ficheiro. Descarregue-o para o abrir."
                                                      : "The preview of this file couldn’t be made. Download it to open it."));
          }, () => { if (box.isConnected) box.replaceWith(noViewer(item)); });
        return box;
      } },
    { test: (t) => t.startsWith("image/"), show: (url, name) => h("img", { src: url, alt: name, className: "viewer-img" }) },
    { test: (t) => t === "application/pdf", show: (url, name) => h("iframe", { src: url, title: name, className: "viewer-frame" }) },
    { test: (t) => t.startsWith("video/"), show: (url) => h("video", { src: url, controls: true, className: "viewer-media" }) },
    { test: (t) => t.startsWith("audio/"), show: (url) => h("audio", { src: url, controls: true, className: "viewer-audio" }) },
    { test: isText, show: (url) => {
        const pre = h("pre", { className: "viewer-text" });
        pre.textContent = PT ? "A carregar…" : "Loading…";
        fetch(url, { credentials: "same-origin" }).then((r) => r.ok ? r.text() : Promise.reject(r.status))
          .then((text) => { pre.textContent = text.length > 2e6 ? text.slice(0, 2e6) + "\n…" : text; },
                () => { pre.textContent = PT ? "Não foi possível abrir o ficheiro." : "The file could not be opened."; });
        return pre;
      } },
  ];
  function h(tag, props) { return Object.assign(document.createElement(tag), props || {}); }
  const downloadUrl = (url) => url + (url.includes("?") ? "&" : "?") + "download=1";

  let viewer = null, viewItems = [], viewAt = 0;
  function buildViewer() {
    viewer = h("dialog", { className: "viewer" });
    viewer.setAttribute("aria-label", PT ? "Ver ficheiro" : "File viewer");
    viewer.innerHTML = `<div class="viewer-bar">
        <div class="viewer-title"><strong data-v-name></strong><span data-v-meta></span></div>
        <div class="viewer-actions">
          <button type="button" class="btn btn-ghost btn-sm" data-v-prev title="${PT ? "Anterior" : "Previous"} (←)" aria-label="${PT ? "Anterior" : "Previous"}">${ICON_SVG.prev}</button>
          <span class="viewer-count tabular-nums" data-v-count></span>
          <button type="button" class="btn btn-ghost btn-sm" data-v-next title="${PT ? "Seguinte" : "Next"} (→)" aria-label="${PT ? "Seguinte" : "Next"}">${ICON_SVG.next}</button>
          <a class="btn btn-outline btn-sm" data-v-download>${ICON_SVG.download}<span>${PT ? "Descarregar" : "Download"}</span></a>
          <button type="button" class="btn btn-ghost btn-sm" data-v-info title="${PT ? "Mais informações" : "More info"} (I)" aria-label="${PT ? "Mais informações" : "More info"}" aria-pressed="false">${ICON_SVG.info}</button>
          <a class="btn btn-ghost btn-sm" data-v-tab target="_blank" rel="noopener" title="${PT ? "Abrir num separador novo" : "Open in a new tab"}" aria-label="${PT ? "Abrir num separador novo" : "Open in a new tab"}">${ICON_SVG.external}</a>
          <button type="button" class="btn btn-ghost btn-sm" data-v-close title="${PT ? "Fechar" : "Close"} (Esc)" aria-label="${PT ? "Fechar" : "Close"}">${ICON_SVG.close}</button>
        </div>
      </div>
      <div class="viewer-body">
        <div class="viewer-main">
          <div class="viewer-stage" data-v-stage></div>
          <button type="button" class="viewer-side is-prev" data-v-prev aria-label="${PT ? "Anterior" : "Previous"}" title="${PT ? "Anterior" : "Previous"} (←)">${ICON_SVG.prev}</button>
          <button type="button" class="viewer-side is-next" data-v-next aria-label="${PT ? "Seguinte" : "Next"}" title="${PT ? "Seguinte" : "Next"} (→)">${ICON_SVG.next}</button>
          <nav class="viewer-roll" data-v-roll aria-label="${PT ? "Ficheiros" : "Files"}"></nav>
        </div>
        <aside class="viewer-info" data-v-info-panel aria-label="${PT ? "Mais informações" : "More info"}"></aside></div>`;
    viewer.addEventListener("click", (ev) => {
      if (ev.target === viewer || ev.target.matches("[data-v-stage]") || ev.target.closest("[data-v-close]")) viewer.close();
      else if (ev.target.closest("[data-v-info]")) toggleInfo();
      else if (ev.target.closest("[data-v-prev]")) step(-1);
      else if (ev.target.closest("[data-v-next]")) step(1);
      else if (ev.target.closest("[data-v-go]")) { viewAt = Number(ev.target.closest("[data-v-go]").dataset.vGo); render(); }
    });
    viewer.addEventListener("keydown", (ev) => {
      if (ev.target.closest("video, audio")) return;
      if (ev.key === "ArrowLeft") { ev.preventDefault(); step(-1); }
      if (ev.key === "ArrowRight") { ev.preventDefault(); step(1); }
      if ((ev.key === "i" || ev.key === "I") && !ev.target.closest("input, textarea")) { ev.preventDefault(); toggleInfo(); }
    });
    viewer.addEventListener("close", () => { $("[data-v-stage]", viewer).replaceChildren(); });
    // On a phone: swipe left or right on the file for the next or the previous one.
    let touch = null;
    viewer.addEventListener("touchstart", (ev) => {
      touch = ev.touches.length === 1 && ev.target.closest("[data-v-stage]") ? { x: ev.touches[0].clientX, y: ev.touches[0].clientY } : null;
    }, { passive: true });
    viewer.addEventListener("touchend", (ev) => {
      if (!touch) return;
      const t = ev.changedTouches[0], dx = t.clientX - touch.x, dy = Math.abs(t.clientY - touch.y);
      touch = null;
      if (Math.abs(dx) > 50 && dy < 60 && !(window.visualViewport && window.visualViewport.scale > 1.05)) step(dx < 0 ? 1 : -1);
    }, { passive: true });
    try { if (localStorage.getItem(INFO_KEY)) { viewer.classList.add("show-info"); $("[data-v-info]", viewer).setAttribute("aria-pressed", "true"); } } catch (e) {}
    document.body.appendChild(viewer);
  }
  function step(by) {
    if (viewItems.length < 2) return;
    viewAt = (viewAt + by + viewItems.length) % viewItems.length;
    render();
  }
  function render() {
    const item = viewItems[viewAt];
    $("[data-v-name]", viewer).textContent = item.name;
    $("[data-v-meta]", viewer).textContent = item.meta || "";
    const many = viewItems.length > 1;
    for (const sel of ["[data-v-prev]", "[data-v-next]", "[data-v-count]"]) $$(sel, viewer).forEach((el) => { el.hidden = !many; });
    showRoll(many);
    $("[data-v-count]", viewer).textContent = `${viewAt + 1} / ${viewItems.length}`;
    $("[data-v-download]", viewer).href = downloadUrl(item.url);
    $("[data-v-tab]", viewer).href = item.url;
    const viewerFor = VIEWERS.find((v) => v.test(item.type, item));
    $("[data-v-stage]", viewer).replaceChildren(viewerFor ? viewerFor.show(item.url, item.name, item) : noViewer(item));
    showInfo(item);
  }
  // The filmstrip under the file: one thumbnail a file (the picture, or the icon its row shows), numbered in the
  // top left corner over a shade so the number reads on any picture. Built once a viewer opens, then only marked.
  let rollFor = null;
  function showRoll(many) {
    const roll = $("[data-v-roll]", viewer);
    viewer.classList.toggle("has-roll", many);
    roll.hidden = !many;
    if (!many) return;
    if (rollFor !== viewItems) {
      rollFor = viewItems;
      roll.replaceChildren(...viewItems.map((item, i) => {
        const b = h("button", { type: "button", className: "viewer-thumb", title: item.name });
        b.dataset.vGo = i;
        b.setAttribute("aria-label", `${i + 1}: ${item.name}`);
        const thumb = item.el.closest(".file-row")?.querySelector(".file-thumb");
        const pic = thumb?.dataset.thumb || (item.type.startsWith("image/") ? item.url : "");
        if (pic) {
          const img = h("img", { src: pic, alt: "", loading: "lazy" });
          img.addEventListener("error", () => { img.replaceWith(...[...(thumb ? thumb.cloneNode(true).childNodes : [])]); });
          b.append(img);
        } else if (thumb) b.innerHTML = thumb.innerHTML;
        else b.innerHTML = ICON_SVG.file;
        const group = item.el.closest(".file-group");
        if (group) b.style.setProperty("--g-h", getComputedStyle(group).getPropertyValue("--g-h"));
        b.classList.toggle("in-group", !!group);
        b.append(h("span", { className: "viewer-thumb-num tabular-nums", textContent: i + 1 }));
        return b;
      }));
    }
    $$(".viewer-thumb", roll).forEach((b, i) => {
      const on = i === viewAt;
      b.classList.toggle("is-on", on);
      if (on) { b.setAttribute("aria-current", "true"); b.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" }); }
      else b.removeAttribute("aria-current");
    });
  }
  // "More info": what the app knows about the file (common.views.file_info) and what the media says once it
  // loads (a picture's size, a video's length). Stays open from one file to the next, and next time.
  const INFO_KEY = "noesis.viewerInfo", infoCache = new Map();
  function toggleInfo() {
    const on = !viewer.classList.contains("show-info");
    try { localStorage.setItem(INFO_KEY, on ? "1" : ""); } catch (e) {}
    viewer.classList.toggle("show-info", on);
    $("[data-v-info]", viewer).setAttribute("aria-pressed", on);
    showInfo(viewItems[viewAt]);
  }
  const infoUrl = (item) => item.el.dataset.info || ((item.url.match(/\/files\/a\/(\d+)\//) || [])[1] ? `/files/a/${item.url.match(/\/files\/a\/(\d+)\//)[1]}/info/` : "");
  function showInfo(item) {
    const panel = $("[data-v-info-panel]", viewer);
    if (!viewer.classList.contains("show-info") || !item) { panel.replaceChildren(); return; }
    const dl = h("dl", { className: "viewer-info-list" });
    const head = h("h3", { className: "viewer-info-name", textContent: item.name });
    const desc = h("p", { className: "viewer-info-desc" });
    panel.replaceChildren(head, desc, dl);
    const row = (label, value) => {
      if (value === "" || value == null) return;
      dl.append(h("dt", { textContent: label }), h("dd", { textContent: value }));
    };
    const media = () => {
      const el = $("[data-v-stage] img, [data-v-stage] video, [data-v-stage] audio", viewer);
      if (!el) return;
      const add = () => {
        if (el.tagName === "IMG" && el.naturalWidth && !dl.textContent.includes("px"))
          row(PT ? "Dimensões" : "Dimensions", `${el.naturalWidth} × ${el.naturalHeight} px`);
        if (el.duration && isFinite(el.duration)) {
          const t = Math.round(el.duration), m = Math.floor(t / 60), sec = String(t % 60).padStart(2, "0");
          row(PT ? "Duração" : "Length", `${m}:${sec}`);
          if (el.videoWidth) row(PT ? "Dimensões" : "Dimensions", `${el.videoWidth} × ${el.videoHeight} px`);
        }
      };
      if ((el.tagName === "IMG" && el.complete) || el.readyState >= 1) add();
      else el.addEventListener(el.tagName === "IMG" ? "load" : "loadedmetadata", add, { once: true });
    };
    const url = infoUrl(item);
    if (!url) { row(PT ? "Endereço" : "Address", item.url); media(); return; }
    const fill = (info) => {
      if (!head.isConnected) return;
      head.textContent = info.name || item.name;
      desc.textContent = info.description || "";
      desc.hidden = !info.description;
      (info.rows || []).forEach(([label, value]) => row(label, value));
      media();
    };
    if (infoCache.has(url)) return fill(infoCache.get(url));
    dl.append(h("dd", { className: "text-muted-foreground", textContent: PT ? "A carregar…" : "Loading…" }));
    fetch(url, { credentials: "same-origin" }).then((r) => r.ok ? r.json() : Promise.reject(r.status))
      .then((info) => { infoCache.set(url, info); dl.replaceChildren(); fill(info); },
            () => { dl.replaceChildren(); row(PT ? "Endereço" : "Address", item.url); media(); });
  }
  function noViewer(item, why) {
    const body = h("div", { className: "viewer-none" });
    body.innerHTML = `${ICON_SVG.file}<p><strong></strong></p><p class="text-sm text-muted-foreground"></p>`
      + `<a class="btn btn-primary" href="${downloadUrl(item.url)}">${ICON_SVG.download}<span>${PT ? "Descarregar" : "Download"}</span></a>`;
    $("strong", body).textContent = item.name;
    $("p.text-sm", body).textContent = why || (PT ? "Este tipo de ficheiro ainda não se pode ver aqui. Descarregue-o para o abrir."
                                                   : "This kind of file can’t be shown here yet. Download it to open it.");
    return body;
  }
  function itemFrom(el) {
    const url = el.tagName === "IMG" ? (el.closest(STORED)?.getAttribute("href") || el.getAttribute("src")) : el.getAttribute("href");
    return { url, el, name: el.dataset.name || el.getAttribute("alt") || fileName(url), meta: el.dataset.meta || "",
             type: el.tagName === "IMG" ? (el.dataset.type || "image/*") : typeOf(el, url),
             preview: el.tagName === "IMG" ? "" : previewOf(el, url) };
  }
  const STORED = `a[href^='/files/a/'], a[href^='${location.origin}/files/a/']`;
  const PROSE = `.prose-md a[href^='/files/a/'], .prose-md a[href^='${location.origin}/files/a/'], .prose-md img`;
  function viewable(group) {
    return [...group.querySelectorAll(`[data-view], ${PROSE}`)]
      .filter((el) => !wrapsPicture(el) && !el.closest("[data-no-view]") && !foreignImage(el));
  }
  // A picture inside a link to somewhere else keeps its link.
  const foreignImage = (el) => el.tagName === "IMG" && !el.closest("[data-view]") && el.closest("a") && !el.closest(STORED);
  // In saved text, a link around a picture counts as the picture (once).
  const wrapsPicture = (el) => el.tagName === "A" && !el.matches("[data-view]") && el.querySelector("img");
  function openViewer(el) {
    if (!viewer) buildViewer();
    const group = el.closest("[data-view-group], .prose-md") || document.body;
    const els = viewable(group);
    viewItems = els.map(itemFrom);
    viewAt = Math.max(0, els.indexOf(el));
    if (!viewItems.length) { viewItems = [itemFrom(el)]; viewAt = 0; }
    render();
    if (typeof hideTip === "function") hideTip();
    viewer.showModal();
  }
  window.noesisView = openViewer;
  document.addEventListener("click", (ev) => {
    if (ev.defaultPrevented || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
    const el = ev.target.closest && (ev.target.closest("[data-view]") || ev.target.closest(PROSE));
    if (!el || el.closest(".viewer, [data-no-view], .cm-editor") || foreignImage(el)) return;
    ev.preventDefault();
    openViewer(wrapsPicture(el) ? el.querySelector("img") : el);
  });

  /* ---------------------------------------------------------- attaching files */
  // Each box is its own form: choosing a file sends it at once, and so does dropping files on the box.
  function sendAttach(form, files, opts) {
    const input = $("input[type=file]", form);
    const max = Number(form.closest("[data-max-bytes]")?.dataset.maxBytes || 0);
    const big = [...files].filter((f) => max && f.size > max).map((f) => f.name);
    if (big.length) {
      window.noesisConfirm((PT ? "Demasiado grande (mais de " : "Too large (over ") + Math.round(max / 1048576) + " MB): " + big.join(", "), "OK");
      input.value = "";
      return;
    }
    if (files !== input.files) {
      const dt = new DataTransfer();
      [...files].slice(0, input.multiple ? files.length : 1).forEach((f) => dt.items.add(f));
      input.files = dt.files;
    }
    // Several at once: ask whether they go as a group, and with which tag.
    if (input.files.length > 1 && !opts) return askGroup(form, input);
    $$("[data-attach-extra]", form).forEach((el) => el.remove());
    for (const [name, value] of Object.entries(opts || {})) {
      for (const v of Array.isArray(value) ? value : [value]) {
        const extra = h("input", { type: "hidden", name, value: v });
        extra.setAttribute("data-attach-extra", "");
        form.append(extra);
      }
    }
    form.classList.add("is-busy");
    $(".font-medium", form).textContent = PT ? "A enviar…" : "Sending…";
    form.requestSubmit ? form.requestSubmit() : form.submit();
  }
  // Several files at once: the dialog lists them in order. Ticked ones can be put together in a group (as many
  // groups as wanted), the others go on their own; rows are dragged (or moved with ↑ ↓ on the grip) to change
  // the order; each can be renamed (the extension stays) and described. Sent as group=, name=, description=,
  // one of each per file, in the order of the files.
  const GROUP_HUES = [210, 30, 150, 285, 345, 85, 185, 255, 5, 120];
  function askGroup(form, input) {
    const dlg = $("[data-group-dialog]");
    if (!dlg) return sendAttach(form, input.files, {});
    const list = $("[data-up-list]", dlg), L = list.dataset;
    const files = [...input.files];
    $("[data-group-title]", dlg).textContent = PT ? `${files.length} ficheiros escolhidos` : `${files.length} files chosen`;
    list.replaceChildren(...files.map((f, i) => {
      const dot = f.name.lastIndexOf(".");
      const stem = dot > 0 ? f.name.slice(0, dot) : f.name, ext = dot > 0 ? f.name.slice(dot) : "";
      const li = h("li", { className: "upload-row" });
      li.dataset.index = i;
      li.dataset.group = "";
      li.innerHTML = `<button type="button" class="file-grip" data-up-grip draggable="true">${ICON_SVG.grip}</button>
        <input type="checkbox" data-up-tick>
        <span class="upload-pill" data-up-pill></span>
        <span class="upload-fields"><span class="flex min-w-0 items-center gap-1"><input type="text" class="input input-sm w-full" data-up-name maxlength="200"><span class="shrink-0 text-xs text-muted-foreground"></span></span>
          <input type="text" class="input input-sm w-full" data-up-desc maxlength="2000"></span>`;
      $("[data-up-grip]", li).title = L.moveLabel;
      $("[data-up-grip]", li).setAttribute("aria-label", L.moveLabel);
      $("[data-up-tick]", li).setAttribute("aria-label", `${L.tickLabel}: ${f.name}`);
      Object.assign($("[data-up-name]", li), { value: stem, placeholder: stem });
      $("[data-up-name]", li).setAttribute("aria-label", `${L.nameLabel}: ${f.name}`);
      $("[data-up-name]", li).nextElementSibling.textContent = ext;
      $("[data-up-desc]", li).placeholder = L.descLabel;
      $("[data-up-desc]", li).setAttribute("aria-label", `${L.descLabel}: ${f.name}`);
      return li;
    }));
    $("[data-up-all]", dlg).checked = false;
    resetTagFields(dlg);
    const rows = () => $$(".upload-row", list);
    function refresh() {
      // Groups are numbered by where their first file is; a "group" of one file is just a file.
      const count = {};
      rows().forEach((r) => { if (r.dataset.group) count[r.dataset.group] = (count[r.dataset.group] || 0) + 1; });
      rows().forEach((r) => { if (r.dataset.group && count[r.dataset.group] < 2) r.dataset.group = ""; });
      const number = {};
      rows().forEach((r) => { const g = r.dataset.group; if (g && !(g in number)) number[g] = Object.keys(number).length + 1; });
      let single = 0;
      rows().forEach((r) => {
        const pill = $("[data-up-pill]", r), n = number[r.dataset.group];
        r.classList.toggle("in-group", !!n);
        if (n) {
          pill.textContent = `${L.groupWord} ${n}`;
          pill.style.setProperty("--tag-h", GROUP_HUES[(n - 1) % GROUP_HUES.length]);
          r.style.setProperty("--tag-h", GROUP_HUES[(n - 1) % GROUP_HUES.length]);
        } else { pill.textContent = L.alone; pill.style.removeProperty("--tag-h"); r.style.removeProperty("--tag-h"); single++; }
      });
      const groups = Object.keys(number).length;
      // One name field per group, in the order the groups come; what was typed stays while groups change.
      const box = $("[data-up-groups]", dlg);
      $$(".upload-group-name", box).forEach((row) => { groupNames[row.dataset.key] = $("input", row).value; });
      $$(".upload-group-name", box).forEach((row) => row.remove());
      Object.entries(number).forEach(([key, n]) => {
        const row = h("label", { className: "upload-group-name" });
        row.dataset.key = key;
        row.innerHTML = `<span class="upload-pill"></span><input type="text" class="input input-sm w-full" maxlength="120">`;
        const pill = $(".upload-pill", row);
        pill.textContent = `${L.groupWord} ${n}`;
        pill.style.setProperty("--tag-h", GROUP_HUES[(n - 1) % GROUP_HUES.length]);
        Object.assign($("input", row), { value: groupNames[key] || "", placeholder: box.dataset.placeholder });
        box.append(row);
      });
      box.hidden = !groups;
      $("[data-up-summary]", dlg).textContent = PT
        ? `${groups} ${groups === 1 ? "grupo" : "grupos"}, ${single} ${single === 1 ? "solto" : "soltos"}`
        : `${groups} ${groups === 1 ? "group" : "groups"}, ${single} on ${single === 1 ? "its" : "their"} own`;
      const ticked = rows().filter((r) => $("[data-up-tick]", r).checked).length;
      $("[data-up-group]", dlg).disabled = ticked < 2;
      $("[data-up-single]", dlg).disabled = ticked < 1;
      $("[data-up-all]", dlg).checked = ticked === rows().length;
      $("[data-up-all]", dlg).indeterminate = ticked > 0 && ticked < rows().length;
    }
    let nextGroup = 1;
    const groupNames = {};
    $$(".upload-group-name", $("[data-up-groups]", dlg)).forEach((row) => row.remove());
    const ticked = () => rows().filter((r) => $("[data-up-tick]", r).checked);
    const untick = () => rows().forEach((r) => { $("[data-up-tick]", r).checked = false; });
    dlg.onclick = (ev) => {
      if (ev.target.closest("[data-group-cancel]")) { dlg.close(); return; }
      if (ev.target.closest("[data-up-group]")) {
        const g = String(nextGroup++);
        ticked().forEach((r) => { r.dataset.group = g; });
        untick(); refresh(); return;
      }
      if (ev.target.closest("[data-up-single]")) { ticked().forEach((r) => { r.dataset.group = ""; }); untick(); refresh(); return; }
      if (ev.target.closest("[data-up-everything]")) {
        const g = String(nextGroup++);
        rows().forEach((r) => { r.dataset.group = g; });
        untick(); refresh(); return;
      }
      if (!ev.target.closest("[data-up-send]")) return;
      const data = new FormData($("form", dlg));
      if (data.get("tag") === "new" && !String(data.get("tag_name") || "").trim()) { $("[name=tag_name]", dlg).focus(); return; }
      const order = rows();
      const dt = new DataTransfer();
      order.forEach((r) => dt.items.add(files[+r.dataset.index]));
      input.files = dt.files;
      dlg.onclose = null;
      dlg.close();
      sendAttach(form, input.files, {
        group: order.map((r) => r.dataset.group), name: order.map((r) => $("[data-up-name]", r).value),
        description: order.map((r) => $("[data-up-desc]", r).value),
        group_name: $$(".upload-group-name", dlg).map((row) => `${row.dataset.key}:${$("input", row).value}`),
        tag: data.get("tag") || "", tag_name: data.get("tag_name") || "", tag_hue: data.get("tag_hue") || "" });
    };
    dlg.onchange = (ev) => {
      if (ev.target.matches("[data-up-all]")) rows().forEach((r) => { $("[data-up-tick]", r).checked = ev.target.checked; });
      if (ev.target.matches("[data-up-all], [data-up-tick]")) refresh();
    };
    sortable(list, ".upload-row", "[data-up-grip]", refresh);
    dlg.onclose = () => { input.value = ""; };
    refresh();
    dlg.showModal();
    $("[data-up-send]", dlg).focus();
  }

  /* ---------------------------------------------------------- reordering */
  // Items of a list move by dragging their grip, or with ↑ ↓ while the grip has the focus. done() runs after a move.
  function sortable(list, itemSel, gripSel, done) {
    if (list._sortable) { list._sortableDone = done; return; }
    list._sortable = true;
    list._sortableDone = done;
    let dragged = null;
    const own = (el) => el && el.parentElement === list;
    list.addEventListener("dragstart", (ev) => {
      const grip = ev.target.closest && ev.target.closest(gripSel);
      const item = grip && grip.closest(itemSel);
      if (!own(item)) return;
      dragged = item;
      ev.dataTransfer.effectAllowed = "move";
      ev.dataTransfer.setData("text/plain", "");
      try { ev.dataTransfer.setDragImage(item, 16, 16); } catch (e) {}
      requestAnimationFrame(() => item.classList.add("is-dragging"));
      ev.stopPropagation();
    });
    list.addEventListener("dragover", (ev) => {
      if (!dragged) return;
      const over = [...list.children].find((c) => c.matches(itemSel) && c.contains(ev.target));
      ev.preventDefault();
      if (!over || over === dragged) return;
      const r = over.getBoundingClientRect();
      list.insertBefore(dragged, ev.clientY > r.top + r.height / 2 ? over.nextSibling : over);
    });
    list.addEventListener("drop", (ev) => { if (dragged) ev.preventDefault(); });
    list.addEventListener("dragend", () => {
      if (!dragged) return;
      dragged.classList.remove("is-dragging");
      dragged = null;
      list._sortableDone && list._sortableDone();
    });
    list.addEventListener("keydown", (ev) => {
      const grip = ev.target.closest && ev.target.closest(gripSel);
      const item = grip && grip.closest(itemSel);
      if (!own(item) || (ev.key !== "ArrowUp" && ev.key !== "ArrowDown")) return;
      ev.preventDefault();
      const to = ev.key === "ArrowUp" ? item.previousElementSibling : item.nextElementSibling;
      if (!to || !to.matches(itemSel)) return;
      list.insertBefore(item, ev.key === "ArrowUp" ? to : to.nextSibling);
      grip.focus();
      list._sortableDone && list._sortableDone();
    });
  }

  // §6 of a ticket: the order of files and groups, and of the files in each group, is saved as it changes.
  function saveFileOrder(top) {
    const data = new URLSearchParams();
    // Groups are numbered as they come: "Group 2 · File 3 of 5".
    $$(":scope > .file-group", top).forEach((g, i) => {
      const label = (top.dataset.groupText || "{g}").replace("{g}", i + 1);
      g.style.setProperty("--g-h", GROUP_HUES[i % GROUP_HUES.length]);
      const head = $("[data-group-num]", g);
      if (head) head.textContent = label;
      $$(".file-open", g).forEach((o) => { o.dataset.meta = o.dataset.meta.replace(/^[^·]*(?= · )/, label); });
    });
    $$(":scope > [data-order-item]", top).forEach((el) => data.append("item", el.dataset.orderItem));
    $$("[data-order-group]", top).forEach((g) => {
      const rows = $$(":scope > [data-order-item]", g), of = top.dataset.ofText || "", long = top.dataset.ofLong || of;
      rows.forEach((row, i) => {
        data.append("in", `${g.dataset.orderGroup}:${row.dataset.orderItem.split("-")[1]}`);
        const fill = (t) => t.replace("{n}", i + 1).replace("{of}", rows.length);
        const label = $("[data-row-of]", row), open = $(".file-open", row);
        if (label) label.textContent = fill(of);  // "3 of 5", before the name
        if (open && label) {
          const parts = open.dataset.meta.split(" · ");
          parts[1] = fill(long);  // the viewer's line: "Group 2 · File 3 of 5 · …"
          open.dataset.meta = parts.join(" · ");
        }
      });
    });
    clearTimeout(top._saveTimer);
    top._saveTimer = setTimeout(() => post(top.dataset.orderUrl, data), 300);
  }
  $$("[data-order-list]:not([data-order-group])").forEach((top) => {
    const save = () => saveFileOrder(top);
    sortable(top, "[data-order-item]", "[data-order-grip]", save);
    $$("[data-order-group]", top).forEach((g) => sortable(g, "[data-order-item]", "[data-order-grip]", save));
  });

  /* ---------------------------------------------------------- files: collapse, search and view */
  // [data-collapse=key] hides what its aria-controls names; remembered per key.
  const COLLAPSE_KEY = "noesis.collapsed";
  const collapsed = () => { try { return JSON.parse(localStorage.getItem(COLLAPSE_KEY) || "{}"); } catch (e) { return {}; } };
  function setCollapsed(btn, shut, remember) {
    const body = document.getElementById(btn.getAttribute("aria-controls"));
    if (!body) return;
    body.hidden = shut;
    btn.setAttribute("aria-expanded", String(!shut));
    btn.closest(".file-group, .ficha-sec")?.classList.toggle("is-collapsed", shut);
    if (remember) {
      const all = collapsed();
      if (shut) all[btn.dataset.collapse] = 1; else delete all[btn.dataset.collapse];
      try { localStorage.setItem(COLLAPSE_KEY, JSON.stringify(all)); } catch (e) {}
    }
  }
  const shutNow = collapsed();
  $$("[data-collapse]").forEach((btn) => { if (shutNow[btn.dataset.collapse]) setCollapsed(btn, true, false); });
  // "Collapse all" in §6: every group at once; reads "Expand all" while they are all collapsed.
  function syncCollapseAll() {
    $$("[data-collapse-all]").forEach((all) => {
      const btns = $$(".file-group [data-collapse]", all.closest(".ficha-body"));
      const shut = btns.length > 0 && btns.every((b) => b.getAttribute("aria-expanded") === "false");
      all.setAttribute("aria-pressed", String(shut));
      $("[data-collapse-all-text]", all).textContent = shut ? all.dataset.textOpen : all.dataset.textShut;
    });
  }
  document.addEventListener("click", (ev) => {
    const all = ev.target.closest && ev.target.closest("[data-collapse-all]");
    if (all) {
      const shut = all.getAttribute("aria-pressed") !== "true";
      $$(".file-group [data-collapse]", all.closest(".ficha-body")).forEach((b) => setCollapsed(b, shut, true));
      syncCollapseAll();
      return;
    }
    const btn = ev.target.closest && ev.target.closest("[data-collapse]");
    if (btn) { setCollapsed(btn, btn.getAttribute("aria-expanded") === "true", true); syncCollapseAll(); }
  });
  syncCollapseAll();

  // Search: a file shows when every word typed is in its name, original name, description, tag or group; a group
  // shows with the files that match. Cards or list: remembered.
  const fold = (t) => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  $$("[data-file-tools]").forEach((tools) => {
    const section = tools.closest(".ficha-body"), list = $(".file-list[data-order-list]", section);
    const input = $("[data-file-search]", tools), found = $("[data-file-found]", tools), none = $("[data-file-none]", section);
    const rows = $$(".file-row", list);
    function filter() {
      const words = fold(input.value).split(/\s+/).filter(Boolean);
      let shown = 0;
      rows.forEach((row) => {
        const hit = words.every((w) => fold(row.dataset.search).includes(w));
        row.hidden = !hit;
        shown += hit;
      });
      $$(":scope > .file-group", list).forEach((g) => {
        const any = $$(".file-row", g).some((r) => !r.hidden);
        g.hidden = !any;
        // While searching, a collapsed group opens to show what matched.
        const btn = $("[data-collapse]", g), body = btn && document.getElementById(btn.getAttribute("aria-controls"));
        if (body && words.length && any) body.hidden = false;
        else if (body && !words.length) body.hidden = btn.getAttribute("aria-expanded") === "false";
      });
      found.textContent = words.length ? found.dataset.text.replace("{n}", shown).replace("{total}", rows.length) : "";
      none.hidden = !words.length || shown > 0;
      $$("[data-order-grip]", list).forEach((g) => { g.disabled = words.length > 0; });  // no moving while filtered
    }
    input.addEventListener("input", filter);
    const VIEW_KEY = "noesis.fileView";
    function view(v) {
      list.classList.toggle("is-compact", v === "list");
      $$("[data-file-view]", tools).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.fileView === v)));
    }
    tools.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-file-view]");
      if (!b) return;
      view(b.dataset.fileView);
      try { localStorage.setItem(VIEW_KEY, b.dataset.fileView); } catch (e) {}
    });
    try { view(localStorage.getItem(VIEW_KEY) || "cards"); } catch (e) { view("cards"); }
  });

  /* ---------------------------------------------------------- file tags */
  // In the tag fields, a new tag shows a preview in its colour as it is typed; typing a name picks "New tag".
  function resetTagFields(scope, current) {
    const fields = $("[data-tag-fields]", scope);
    if (!fields) return;
    const pick = $(`input[name=tag][value="${current || ""}"]`, fields) || $("input[name=tag][value='']", fields);
    pick.checked = true;
    $("[name=tag_name]", fields).value = "";
    const suggested = $(".tag-swatch.is-suggested input", fields);
    if (suggested) suggested.checked = true;
    syncTagFields(fields);
  }
  function syncTagFields(fields) {
    const isNew = $("input[name=tag]:checked", fields)?.value === "new";
    $("[data-tag-new-fields]", fields).hidden = !isNew;
    const preview = $("[data-tag-preview]", fields);
    const hue = $("input[name=tag_hue]:checked", fields)?.value;
    if (hue) preview.style.setProperty("--tag-h", hue);
    $("span", preview).textContent = $("[name=tag_name]", fields).value.trim() || (PT ? "Nova etiqueta" : "New tag");
  }
  document.addEventListener("input", (ev) => {
    const fields = ev.target.closest && ev.target.closest("[data-tag-fields]");
    if (!fields) return;
    if (ev.target.name === "tag_name" && ev.target.value.trim()) $("[data-tag-new]", fields).checked = true;
    syncTagFields(fields);
  });
  document.addEventListener("change", (ev) => {
    const fields = ev.target.closest && ev.target.closest("[data-tag-fields]");
    if (!fields) return;
    syncTagFields(fields);
    if (ev.target.matches("[data-tag-new]")) $("[name=tag_name]", fields).focus();
  });

  /* ---------------------------------------------------------- editing a file */
  // The pencil of a file: its name (the extension stays), description and tag; the tag button of a group: its tag.
  document.addEventListener("click", (ev) => {
    const dlg = $("[data-edit-dialog]");
    if (!dlg) return;
    if (ev.target.closest("[data-edit-cancel]")) { dlg.close(); return; }
    const open = ev.target.closest && ev.target.closest("[data-edit-open]");
    if (!open) return;
    const isFile = open.dataset.editOpen.startsWith("file-"), grouped = "editGrouped" in open.dataset;
    $("[name=target]", dlg).value = open.dataset.editOpen;
    const title = $("[data-edit-title]", dlg);
    title.textContent = isFile ? title.dataset.fileTitle : title.dataset.groupTitle;
    $("[data-edit-group-name]", dlg).textContent = isFile ? "" : open.dataset.editOriginal || "";
    const fileFields = $("[data-edit-file-fields]", dlg), groupFields = $("[data-edit-group-fields]", dlg);
    fileFields.hidden = !isFile;
    $$("input, textarea", fileFields).forEach((el) => { el.disabled = !isFile; });
    groupFields.hidden = isFile;
    $("input", groupFields).disabled = isFile;
    if (!isFile) $("input", groupFields).value = open.dataset.editStem || "";
    if (isFile) {
      $("#edit-name", dlg).value = open.dataset.editStem || "";
      $("[data-edit-ext]", dlg).textContent = open.dataset.editExt || "";
      $("[data-edit-original]", dlg).textContent = open.dataset.editOriginal || "";
      $("[name=description]", dlg).value = open.dataset.editDesc || "";
    }
    const tagFields = $("[data-edit-tag-fields]", dlg);
    tagFields.hidden = grouped;
    $$("input", tagFields).forEach((el) => { el.disabled = grouped; });
    $("[data-edit-grouped-note]", dlg).hidden = !grouped;
    resetTagFields(dlg, open.dataset.editTag);
    if (typeof hideTip === "function") hideTip();
    dlg.showModal();
    (isFile ? $("#edit-name", dlg) : $("#edit-group-name", dlg)).focus();
  });
  document.addEventListener("submit", (ev) => {
    const dlg = ev.target.closest && ev.target.closest("[data-edit-dialog]");
    if (!dlg) return;
    const name = $("[name=tag_name]", dlg);
    if (!name.disabled && $("[data-tag-new]", dlg).checked && !name.value.trim()) { ev.preventDefault(); name.focus(); }
  });

  document.addEventListener("change", (ev) => {
    const form = ev.target.closest && ev.target.closest("form[data-attach]");
    if (form && ev.target.files && ev.target.files.length) sendAttach(form, ev.target.files);
  });
  for (const type of ["dragenter", "dragover"]) document.addEventListener(type, (ev) => {
    const form = ev.target.closest && ev.target.closest("form[data-attach]");
    if (!form || !ev.dataTransfer || ![...ev.dataTransfer.types].includes("Files")) return;
    ev.preventDefault();
    form.classList.add("is-over");
  });
  document.addEventListener("dragleave", (ev) => {
    const form = ev.target.closest && ev.target.closest("form[data-attach]");
    if (form && !form.contains(ev.relatedTarget)) form.classList.remove("is-over");
  });
  document.addEventListener("drop", (ev) => {
    const form = ev.target.closest && ev.target.closest("form[data-attach]");
    if (!form || !ev.dataTransfer || !ev.dataTransfer.files.length) return;
    ev.preventDefault();
    form.classList.remove("is-over");
    sendAttach(form, ev.dataTransfer.files);
  });

  /* ---------------------------------------------------------- loading */
  // A bar along the top while the next page loads; when it takes a moment, the loading overlay (below).
  const bar = document.createElement("div");
  bar.className = "nav-progress";
  bar.setAttribute("aria-hidden", "true");
  let barTimer = 0, barOff = 0;
  function progress(on) {
    clearTimeout(barTimer);
    clearTimeout(barOff);
    if (!on) return bar.classList.remove("is-on");
    if (!bar.isConnected) document.body.appendChild(bar);
    barTimer = setTimeout(() => bar.classList.add("is-on"), 120);
    barOff = setTimeout(() => progress(false), 15000);  // a download, or a stop: don't spin for ever
  }
  document.addEventListener("click", (ev) => {
    const a = ev.target.closest && ev.target.closest("a[href]");
    if (!a || ev.defaultPrevented || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
    if (a.target || a.hasAttribute("download") || a.closest(".md-live, [data-md-editor]")) return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin || !/^https?:$/.test(url.protocol)) return;
    if (url.pathname === location.pathname && url.search === location.search) return;  // same page, or a #section
    if (/^\/(files|data\/export|static|logout)\b/.test(url.pathname)) return;  // downloads and the like
    progress(true);
    showLoading();
  });
  document.addEventListener("submit", (ev) => {
    const f = ev.target;
    if (ev.defaultPrevented || f.hasAttribute("hx-get") || f.hasAttribute("hx-post") || f.target) return;
    // After the confirm dialogs decide; not for downloads (export), which never leave the page.
    setTimeout(() => { if (!ev.defaultPrevented) { progress(true); if (!/\/(export|files|snapshot)\/?$|\/(export|files)\b/.test(new URL(f.action, location.href).pathname)) showLoading(); } }, 0);
  });

  /* ---------------------------------------------------------- loading overlay */
  // Going to another page that takes a moment (a slow connection, a phone): after a short while the page dims
  // and the logo pulses in the middle, so a tap doesn't seem to have done nothing, and a second tap isn't
  // needed. Later it says the connection is slow, and then offers to stay (stops the loading).
  const loading = $("[data-page-loading]");
  let loadingTimers = [];
  function showLoading() {
    if (!loading) return;
    hideLoading();
    const text = $("[data-loading-text]", loading), stay = $("[data-loading-stay]", loading);
    text.dataset.first = text.dataset.first || text.textContent;
    // From the first moment, not only once the overlay shows: no scrolling, clicking or typing in a page that is
    // being left (Escape and "Stay on this page" still work).
    document.documentElement.classList.add("is-page-loading");
    loadingTimers = [
      setTimeout(() => { loading.hidden = false; requestAnimationFrame(() => loading.classList.add("is-on")); }, 350),
      setTimeout(() => { text.textContent = text.dataset.slow; }, 5000),
      setTimeout(() => { text.textContent = text.dataset.stuck; stay.hidden = false; }, 14000),
    ];
  }
  function hideLoading() {
    loadingTimers.forEach(clearTimeout);
    loadingTimers = [];
    if (!loading) return;
    loading.classList.remove("is-on");
    loading.hidden = true;
    document.documentElement.classList.remove("is-page-loading");
    const text = $("[data-loading-text]", loading);
    if (text.dataset.first) text.textContent = text.dataset.first;
    $("[data-loading-stay]", loading).hidden = true;
  }
  loading?.addEventListener("click", (ev) => {
    if (!ev.target.closest("[data-loading-stay]")) return;
    window.stop();
    hideLoading();
    progress(false);
  });
  const pageLoading = () => document.documentElement.classList.contains("is-page-loading");
  document.addEventListener("keydown", (ev) => {
    if (!pageLoading()) return;
    if (ev.key === "Escape") { window.stop(); hideLoading(); progress(false); return; }
    if (!ev.target.closest?.("[data-page-loading]")) { ev.preventDefault(); ev.stopPropagation(); }
  }, true);
  ["wheel", "touchmove"].forEach((t) => document.addEventListener(t, (ev) => { if (pageLoading()) ev.preventDefault(); }, { passive: false, capture: true }));
  // Back to a page kept by the browser (the back button), or a download that didn't leave the page.
  window.addEventListener("pageshow", hideLoading);
  window.addEventListener("focus", () => { if (document.readyState === "complete" && loadingTimers.length === 0) hideLoading(); });
  // HTMX: what is being refreshed fades while it loads (filters, search results…).
  document.addEventListener("htmx:beforeRequest", (ev) => {
    const t = ev.detail.target;
    if (!t || t.closest(".search-pop, [data-picker], [data-md-mention], [data-reuse], .md-pop")) return;
    t._refresh = setTimeout(() => { t.classList.add("is-refreshing"); progress(true); }, 150);
  });
  document.addEventListener("htmx:afterRequest", (ev) => {
    const t = ev.detail.target;
    if (!t) return;
    clearTimeout(t._refresh);
    t.classList.remove("is-refreshing");
    progress(false);
  });

  /* ---------------------------------------------------------- ticket previews */
  // Resting the pointer on a link to a ticket (its code, a row, a mention) shows the ticket at a glance,
  // like a preview on Wikipedia. Fetched once per ticket and page.
  const peekCache = new Map();
  const peek = document.createElement("div");
  peek.className = "peek";
  peek.setAttribute("role", "tooltip");
  let peekFor = null, peekTimer = 0, peekHide = 0;
  const TICKET_URL = /^\/tickets\/(\d+)\/$/;
  function ticketOf(a) {
    if (!a || a.closest(".peek, .md-live, [data-md-editor], .search-pop, [data-picker]")) return null;
    const url = new URL(a.href, location.href);
    const m = url.origin === location.origin && TICKET_URL.exec(url.pathname);
    return m && url.pathname !== location.pathname ? m[1] : null;
  }
  async function showPeek(a, n) {
    if (!peekCache.has(n)) {
      peekCache.set(n, fetch(`/tickets/${n}/peek/`, { headers: { "HX-Request": "true" } }).then((r) => (r.ok ? r.text() : "")).catch(() => ""));
    }
    const html = await peekCache.get(n);
    if (!html || peekFor !== a) return;
    hideTip();
    peek.innerHTML = html;
    if (!peek.isConnected) document.body.appendChild(peek);
    peek.classList.add("is-on");
    const r = a.getBoundingClientRect(), w = peek.offsetWidth, h = peek.offsetHeight;
    const below = r.bottom + 8 + h < innerHeight || r.top - 8 - h < 0;
    peek.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left)) + "px";
    peek.style.top = (below ? r.bottom + 6 : r.top - 6 - h) + "px";
  }
  function closePeek() { clearTimeout(peekTimer); peekFor = null; peek.classList.remove("is-on"); }
  document.addEventListener("pointerover", (ev) => {
    if (ev.pointerType === "touch") return;
    if (ev.target.closest && ev.target.closest(".peek")) { clearTimeout(peekHide); return; }
    const a = ev.target.closest && ev.target.closest("a[href]");
    const n = ticketOf(a);
    if (a === peekFor) { clearTimeout(peekHide); return; }
    if (!n) { clearTimeout(peekTimer); if (peekFor) peekHide = setTimeout(closePeek, 200); return; }
    clearTimeout(peekTimer);
    clearTimeout(peekHide);
    peekFor = a;
    peekTimer = setTimeout(() => showPeek(a, n), 500);
  });
  ["pointerdown", "scroll", "keydown"].forEach((t) => document.addEventListener(t, (ev) => {
    if (t === "scroll" && ev.target.closest && ev.target.closest(".peek")) return;
    closePeek();
  }, true));
  // A link with a ticket preview doesn't also need the browser's hint (its summary).
  document.addEventListener("pointerover", (ev) => {
    const a = ev.target.closest && ev.target.closest("a[href][title]");
    if (a && ticketOf(a)) { a.dataset.tip = ""; a.removeAttribute("title"); }
  }, true);

  /* ---------------------------------------------------------- settings menu */
  // Preferences: the group on screen is marked in the menu on the side.
  (function settingsMenu() {
    const nav = $("[data-settings-nav]");
    if (!nav) return;
    const links = $$("a[href^='#']", nav), seen = new Map();
    const mark = (id) => links.forEach((a) => {
      const on = a.getAttribute("href") === `#${id}`;
      a.classList.toggle("is-on", on);
      if (on) {
        a.setAttribute("aria-current", "true");
        // On a phone the menu is a row of chips: bring this one into view sideways, without moving the page.
        const row = a.parentElement;
        if (row.scrollWidth > row.clientWidth) row.scrollLeft = a.offsetLeft - (row.clientWidth - a.offsetWidth) / 2;
      } else a.removeAttribute("aria-current");
    });
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => seen.set(e.target.id, e.isIntersecting ? e.intersectionRatio : 0));
      const best = [...seen.entries()].sort((a, b) => b[1] - a[1])[0];
      if (best && best[1] > 0) mark(best[0]);
    }, { rootMargin: "-80px 0px -45% 0px", threshold: [0, 0.2, 0.5, 1] });
    links.forEach((a) => { const sec = document.getElementById(a.getAttribute("href").slice(1)); if (sec) io.observe(sec); });
    mark((location.hash || "#profile").slice(1));
  })();

  /* ---------------------------------------------------------- floating cards: whole text, file previews */
  // Two cards in the look of the ticket previews, for the whole app:
  // - Text cut short with an ellipsis (text-overflow, or line-clamp) shows whole when the pointer rests on it.
  //   Nothing to mark up: any such text that is actually cut gets it.
  // - [data-hover-preview] shows a small preview after a longer rest: data-thumb="<picture>" (a photo, or the
  //   first page of a PDF or a document, common/previews.py), or data-text="<file>" for its first lines.
  const fcard = document.createElement("div");
  fcard.className = "peek fcard";
  fcard.setAttribute("role", "tooltip");
  let fcardFor = null, fcardTimer = 0;
  const textCache = new Map();
  const isCut = (el) => el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1;
  function cutText(start) {
    for (let el = start, i = 0; el && el !== document.body && i < 4; el = el.parentElement, i++) {
      if (el.matches("input, textarea, select, .cm-editor *, .peek, .peek *")) return null;
      const cs = getComputedStyle(el);
      const clamps = cs.webkitLineClamp && cs.webkitLineClamp !== "none";
      if ((cs.textOverflow === "ellipsis" || clamps) && isCut(el) && el.textContent.trim()) return el;
    }
    return null;
  }
  function placeCard(el, over) {
    (el.closest("dialog[open]") || document.body).appendChild(fcard);
    fcard.classList.add("is-on");
    const r = el.getBoundingClientRect(), w = fcard.offsetWidth, h = fcard.offsetHeight;
    if (over) {  // the whole text sits where the cut one was, as if it had grown
      fcard.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.left - 9)) + "px";
      fcard.style.top = Math.max(6, Math.min(innerHeight - h - 6, r.top - 7)) + "px";
      return;
    }
    const right = r.right + 10 + w < innerWidth;
    fcard.style.left = (right ? r.right + 10 : Math.max(6, r.left - 10 - w)) + "px";
    fcard.style.top = Math.max(6, Math.min(innerHeight - h - 6, r.top + r.height / 2 - h / 2)) + "px";
  }
  function showWhole(el) {
    if (fcardFor !== el) return;
    hideTip();
    fcard.className = "peek fcard is-whole";
    fcard.textContent = el.textContent.trim().replace(/\s+/g, " ");
    placeCard(el, true);
  }
  function showPreview(el) {
    if (fcardFor !== el) return;
    hideTip();
    fcard.className = "peek fcard is-preview";
    const name = el.closest("[data-name]")?.dataset.name || "";
    const cap = h("span", { className: "fcard-name", textContent: name });
    if (el.dataset.thumb) {
      const img = h("img", { alt: "", src: el.dataset.thumb });
      const box = h("span", { className: "fcard-pic is-loading" }, );
      box.append(img);
      img.addEventListener("load", () => { box.classList.remove("is-loading"); if (fcardFor === el) placeCard(el, false); });
      img.addEventListener("error", () => { box.classList.remove("is-loading"); box.classList.add("is-none");
        box.textContent = PT ? "Sem pré-visualização" : "No preview"; });
      fcard.replaceChildren(box, cap);
    } else if (el.dataset.text) {
      const pre = h("pre", { className: "fcard-text", textContent: PT ? "A carregar…" : "Loading…" });
      fcard.replaceChildren(pre, cap);
      const url = el.dataset.text;
      if (!textCache.has(url)) textCache.set(url, fetch(url, { credentials: "same-origin" })
        .then((r) => (r.ok ? r.text() : "")).then((t) => t.slice(0, 1200)).catch(() => ""));
      textCache.get(url).then((t) => { if (fcardFor === el) { pre.textContent = t.split("\n").slice(0, 14).join("\n") || "—"; placeCard(el, false); } });
    } else return;
    placeCard(el, false);
  }
  function hideCard() { clearTimeout(fcardTimer); fcardFor = null; fcard.classList.remove("is-on"); }
  document.addEventListener("pointerover", (ev) => {
    if (ev.pointerType === "touch" || !ev.target.closest) return;
    const prev = ev.target.closest("[data-hover-preview]");
    const el = prev && (prev.dataset.thumb || prev.dataset.text) ? prev : (ticketOf(ev.target.closest("a[href]")) ? null : cutText(ev.target));
    if (el === fcardFor) return;
    hideCard();
    if (!el) return;
    fcardFor = el;
    fcardTimer = setTimeout(() => (el === prev ? showPreview(el) : showWhole(el)), el === prev ? 700 : 400);
  });
  document.addEventListener("pointerout", (ev) => {
    if (fcardFor && !(ev.relatedTarget && fcardFor.contains(ev.relatedTarget))) hideCard();
  });
  ["pointerdown", "scroll", "keydown"].forEach((t) => document.addEventListener(t, hideCard, true));
  window.addEventListener("blur", hideCard);
  // With a finger there is no hover: a long press on cut-off text shows it whole (instead of the browser's menu,
  // which would only offer to copy part of it). The next tap anywhere closes it.
  document.addEventListener("contextmenu", (ev) => {
    if (!matchMedia("(pointer: coarse)").matches) return;
    const el = cutText(ev.target);
    if (!el || el.closest("a[href]") && !el.closest(".file-row, td, .wrap-phone")) return;
    ev.preventDefault();
    fcardFor = el;
    showWhole(el);
  });

  /* ---------------------------------------------------------- the logo keeps its rhythm across pages */
  // Its 8 s loop is set from the clock, so a new page picks it up where the last one was.
  $$(".logo").forEach((l) => l.style.setProperty("--logo-phase", `-${Math.round((performance.timeOrigin + performance.now()) % 8000)}ms`));

  /* ---------------------------------------------------------- lists: the tools' height, for the sticky heading */
  (function stickyLists() {
    const tools = $(".list-tools");
    if (!tools) return;
    const set = () => document.documentElement.style.setProperty("--tools-h", `${tools.offsetHeight}px`);
    set();
    new ResizeObserver(set).observe(tools);
    // A shadow under the tools once the list runs beneath them.
    const mark = document.createElement("div");
    tools.before(mark);
    new IntersectionObserver(([e]) => tools.classList.toggle("is-stuck", !e.isIntersecting),
      { rootMargin: "-57px 0px 0px 0px" }).observe(mark);
  })();

  /* ---------------------------------------------------------- hints that fit */
  // A box with data-placeholder-short shows that short hint when its full one would be cut off.
  const measure = document.createElement("canvas").getContext("2d");
  function fitPlaceholders(scope) {
    $$("[data-placeholder-short]", scope).forEach((el) => {
      if (!el.dataset.placeholderLong) el.dataset.placeholderLong = el.placeholder;
      if (!el.offsetWidth) return;
      const cs = getComputedStyle(el);
      measure.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
      // The outer width less borders and padding (clientWidth already leaves padding out in some browsers).
      const room = el.getBoundingClientRect().width - parseFloat(cs.borderLeftWidth) - parseFloat(cs.borderRightWidth)
        - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) - 4;
      const full = el.dataset.placeholderLong;
      el.placeholder = measure.measureText(full).width <= room ? full : el.dataset.placeholderShort;
    });
  }
  new ResizeObserver(() => fitPlaceholders(document)).observe(document.documentElement);
  document.fonts?.ready.then(() => fitPlaceholders(document));

  /* ---------------------------------------------------------- boot */
  function boot(scope) {
    fitPlaceholders(scope);
    $$("[data-md-editor]", scope).forEach(setupEditor);
    setupCodeBlocks(scope);
    drawKeys(scope);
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

  // Work log: "Only written" hides what the app recorded by itself (remembered).
  (() => {
    const box = $("[data-log-only-own]"), log = $("#log");
    if (!box || !log) return;
    const KEY = "noesis.logOnlyOwn";
    const apply = () => log.classList.toggle("only-own", box.checked);
    try { box.checked = localStorage.getItem(KEY) === "1"; } catch (e) {}
    apply();
    box.addEventListener("change", () => { apply(); try { localStorage.setItem(KEY, box.checked ? "1" : "0"); } catch (e) {} });
  })();

  // Overview charts: hovering (or focusing) a mark with data-tip="title|line|line" shows it in a small card.
  (() => {
    const tip = $("[data-chart-tip]");
    if (!tip) return;
    const show = (el, x, y) => {
      const [head, ...lines] = el.dataset.tip.split("|");
      tip.replaceChildren();
      const b = document.createElement("b"); b.textContent = head; tip.append(b);
      lines.forEach((l) => { const d = document.createElement("div"); d.textContent = l; tip.append(d); });
      tip.hidden = false;
      const w = tip.offsetWidth, h = tip.offsetHeight;
      tip.style.left = Math.min(window.innerWidth - w - 8, Math.max(8, x + 14)) + "px";
      tip.style.top = Math.max(8, y - h - 12) + "px";
    };
    $$("[data-chart-tips]").forEach((box) => {
      box.addEventListener("pointermove", (ev) => { const el = ev.target.closest("[data-tip]"); if (el) show(el, ev.clientX, ev.clientY); else tip.hidden = true; });
      box.addEventListener("pointerleave", () => { tip.hidden = true; });
      box.addEventListener("focusin", (ev) => { const el = ev.target.closest("[data-tip]"); if (!el) return; const r = el.getBoundingClientRect(); show(el, r.left + r.width / 2, r.top); });
      box.addEventListener("focusout", () => { tip.hidden = true; });
    });
  })();

  // Overview: chart type switches (data-view-switch="name" buttons set data-view on data-view-target="name"), remembered.
  $$("[data-view-switch]").forEach((sw) => {
    const name = sw.dataset.viewSwitch, target = $(`[data-view-target="${name}"]`), KEY = "noesis.chartView." + name;
    if (!target) return;
    const set = (v) => {
      if (!$(`[data-view="${v}"]`, sw)) return;
      target.dataset.view = v;
      $$("[data-view]", sw).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === v)));
    };
    try { set(localStorage.getItem(KEY) || target.dataset.view); } catch (e) {}
    sw.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-view]");
      if (!b) return;
      set(b.dataset.view);
      try { localStorage.setItem(KEY, b.dataset.view); } catch (e) {}
    });
  });
})();
