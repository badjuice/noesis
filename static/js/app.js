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
  function insertAtCursor(ta, text) {
    const s = ta.selectionStart, e = ta.selectionEnd;
    ta.value = ta.value.slice(0, s) + text + ta.value.slice(e);
    ta.selectionStart = ta.selectionEnd = s + text.length;
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }

  async function uploadInto(editor, files) {
    const ta = $("textarea", editor), status = $("[data-md-status]", editor);
    for (const file of files) {
      status.textContent = (root.lang === "pt" ? "A enviar " : "Uploading ") + file.name + "…";
      const fd = new FormData();
      fd.append("file", file, file.name || "pasted.png");
      try {
        const res = await post("/files/upload/", fd);
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || res.statusText);
        const label = data.name.replace(/[\[\]]/g, "");
        insertAtCursor(ta, (data.is_image ? `![${label}](${data.url})` : `[${label}](${data.url})`) + "\n");
        status.textContent = "";
      } catch (err) {
        status.textContent = err.message;
      }
    }
  }

  function setupEditor(editor) {
    if (editor.dataset.ready) return;
    editor.dataset.ready = "1";
    const ta = $("textarea", editor), preview = $("[data-md-preview]", editor);

    $$("[data-md-tab]", editor).forEach((tab) => tab.addEventListener("click", async () => {
      const write = tab.dataset.mdTab === "write";
      $$("[data-md-tab]", editor).forEach((t) => t.classList.toggle("bg-muted", t === tab));
      ta.classList.toggle("is-hidden", !write);
      preview.classList.toggle("is-hidden", write);
      if (!write) {
        preview.textContent = "…";
        const res = await post("/files/preview/", { text: ta.value });
        preview.innerHTML = await res.text();
      }
    }));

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
    editor.addEventListener("dragover", (ev) => { ev.preventDefault(); editor.classList.add("ring-2", "ring-primary/40"); });
    editor.addEventListener("dragleave", () => editor.classList.remove("ring-2", "ring-primary/40"));
    editor.addEventListener("drop", (ev) => {
      editor.classList.remove("ring-2", "ring-primary/40");
      if (ev.dataTransfer.files.length) { ev.preventDefault(); uploadInto(editor, Array.from(ev.dataTransfer.files)); }
    });
    const picker = $("[data-md-file]", editor);
    picker.addEventListener("change", () => { uploadInto(editor, Array.from(picker.files)); picker.value = ""; });
  }

  /* ---------------------------------------------------------- record pickers (ticket form) */
  // A picker fills a group of fields from a saved contact or device and links the record.
  function fillGroup(group, data) {
    const map = JSON.parse(group.dataset.fieldMap);
    for (const [key, fieldId] of Object.entries(map)) {
      const el = document.getElementById(fieldId);
      if (el && key in data) el.value = data[key] ?? "";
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
    $$("input:not([type=hidden]):not([type=checkbox]), textarea", group).forEach((el) => {
      if (!el.closest("[data-picker]")) el.readOnly = linked;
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
    $("[data-md-tab=write]", editor).click();
    item.closest("details").open = false;
    const before = ta.value.slice(0, ta.selectionStart);
    insertAtCursor(ta, (before && !before.endsWith("\n") ? "\n" : "") + item.dataset.reuseText);
    ta.focus();
  });

  /* ---------------------------------------------------------- inline formsets (phones, e-mails, links) */
  document.addEventListener("click", (ev) => {
    const add = ev.target.closest("[data-formset-add]");
    if (!add) return;
    const prefix = add.dataset.formsetAdd;
    const total = document.getElementById(`id_${prefix}-TOTAL_FORMS`);
    const tpl = document.getElementById(`${prefix}-empty`);
    const html = tpl.innerHTML.replace(/__prefix__/g, total.value);
    document.getElementById(`${prefix}-rows`).insertAdjacentHTML("beforeend", html);
    total.value = Number(total.value) + 1;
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

  /* ---------------------------------------------------------- boot */
  function boot(scope) {
    $$("[data-md-editor]", scope).forEach(setupEditor);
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
