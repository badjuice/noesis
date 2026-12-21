# Noesis design language

Chosen on 2026-12-17: **Quiet** for the whole app, with **Ficha** sections on the ticket page and the ticket form.

- **Quiet** is close to stock shadcn/ui: neutral surfaces, thin borders, no shadows. Color goes on icons and small marks, never on surfaces.

Updated on 2026-12-21: each kind of record got its own color and icon, so a screen says what things are before they are read.
- **Ficha** is the paper *Ficha de Assistência Técnica* on screen: numbered headers, ruled lines, square corners.

Noesis uses Django templates, so shadcn's React components can't be installed. We use its token names and its look, written as classes in `static/src/app.css`. The colors are in `static/src/theme.css`.

## Principles

1. **Color means something.** Blue is for things you can act on. Each kind of record has a hue for its icon (below). Other colors are for results, priority, equipment status, warnings and errors.
2. **Square and ruled means "this is on the paper form".** Everything else has rounded corners and light borders.
3. **One main button per area.** The top bar always has "New ticket", so pages don't repeat it.
4. **Reuse before inventing.** If a class below fits, use it. If none does, add one here and in `app.css`.

## Color

Use the token classes (`bg-muted`, `text-muted-foreground`…), never hex values in templates.

| Token | Light | Dark | Use |
|---|---|---|---|
| `background`, `card` | `#ffffff` | `#0a0a0a` | Page and cards |
| `foreground` | `#0a0a0a` | `#fafafa` | Text |
| `muted` | `#f5f5f5` | `#1c1c1c` | Hover, selected filter, Ficha headers, read-only fields |
| `muted-foreground` | `#666666` | `#a1a1a1` | Labels, dates, secondary text |
| `border` | `#e5e5e5` | `#2a2a2a` | Borders and dividers |
| `rule` | `#0a0a0a` | `#737373` | Ficha lines only |
| `sidebar`, `sidebar-accent` | `#fafafa`, `#ececec` | `#121212`, `#262626` | Sidebar, current page |
| `destructive` | `#b91c1c` | `#f87171` | Errors, removing things, high priority |
| `warning` | `#b45309` | `#f0a63a` | Something still to do, stars |
| `success`, `info` | `#15803d`, `#1d4ed8` | `#4ade80`, `#93b4ff` | Messages after an action, What's new |

The two themes change only the blue:

| Theme | `primary` light / dark | `link` light / dark |
|---|---|---|
| Cape Verde flag | `#003893` / `#3b6bd6` | `#003893` / `#9db7ff` |
| Município do Sal logo | `#0672ae` / `#0a78b5` | `#0672ae` / `#6fcdf5` |

`primary` is a background with white text: main button, Ficha number, avatar. `link` is for blue text, focus and selected borders. The flag and logo stripes appear only on the login page.

Text needs a contrast of at least 4.5:1 in both modes.

## Type

- **Geist** for everything, **Geist Mono** (`font-mono`) for N.º Património and serial numbers, where 0 and O must not be confused. Both are bundled; nothing loads from a CDN.
- Ticket codes are Geist with `tabular-nums`, so they line up.
- Sizes: page title 24px (`.page-title`), card title 16px, section title 14px (`.section-title`), body 14px (`text-sm`), secondary 13px (`text-xs`). Nothing smaller than 13px. Dashboard figures are 30px.
- Weights: 400 for text, 500 for labels and buttons, 600 for titles. Sentence case, never all capitals.

## Space and shape

- Steps of 4px. Cards have 16–20px inside, and 16–24px between them.
- Corners: 8px on buttons and inputs, 10px on cards, none on Ficha.
- Shadows only on things that float: the profile menu and the picker list.
- Controls are 36px high. Small ones (`.btn-sm`, filters) are 32px.

## Components

| Class | Use |
|---|---|
| `.btn` + `.btn-primary` | The main action of an area |
| `.btn` + `.btn-outline` | Other actions |
| `.btn` + `.btn-ghost` | Minor actions: Cancel, Edit on a log entry |
| `.btn` + `.btn-danger` | Removing something. Ask first with `data-confirm` |
| `.card`, `.card-head` | Any group that is not part of the paper form |
| `.thead` | Table headers |
| `.chip`, `.chip-on` | List filters |
| `.badge` | A plain tag: type of request (with its icon), archived. With `.eq`: equipment status |
| `.status` | A ticket's result, and nothing else (`tickets/_badge.html`) |
| `.flash` | Message after an action |
| `components/field.html` | Every form field: label above, help below, error in red with a red border |
| `.prose-md` | Markdown written by people (work log, observations, notes) |
| `.prose-md` + `.prose-article` | A knowledge base article: a little larger, with a shorter line for reading |

Icons come from `components/icon.html`, 16px, in the color of the text unless a rule below gives them one. No emoji.

### Kinds of record

Each kind of record has one hue and one icon, the same everywhere: sidebar, page title, dashboard, search, lists. The hue colors only the icon (`.hue-icon`) or a `.tile`, the icon on a light wash of the hue. Text stays in the text colors.

| Kind | Icon | Class | Light | Dark |
|---|---|---|---|---|
| Help desk (tickets) | `ticket` | `.hue-tickets` | `#4f46e5` | `#a5b4fc` |
| Knowledge base | `book` | `.hue-knowledge` | `#b45309` | `#fbbf24` |
| Reminders | `bell` | `.hue-reminders` | `#0284c7` | `#7dd3fc` |
| Contacts | `users` | `.hue-contacts` | `#db2777` | `#f9a8d4` |
| Inventory | `box` | `.hue-inventory` | `#0d9488` | `#5eead4` |
| Dashboard | `home` | `.hue-home` | `link` | `link` |

`.hue-warning`, `.hue-danger`, `.hue-success` and `.hue-neutral` give a tile the color of a state, as on the dashboard figures.

```html
<h1 class="page-title flex items-center gap-3"><span class="tile hue-inventory">{% icon "box" "h-[18px] w-[18px]" %}</span>Inventory</h1>
```

Tiles: `.tile` 32px (list rows, page titles), `.tile-sm` 24px (card headers, search), `.tile-lg` 40px (a record's page, empty states).

### What a thing is

- **Equipment type:** `{% icon e.kind|kind_icon %}`, in an inventory tile. Desktop, laptop, printer, scanner, monitor, network (router), phone; anything else is a box.
- **Type of request:** `{% icon t.category|category_icon %}` in the text color, beside the summary and on the badge. Fault ⚡ zap, software app, network wifi, printing printer, e-mail mail, system layers, installation download, maintenance wrench, security shield, access key, other tag.
- **Priority:** `.prio .prio-<value>` with `{% icon t.priority|priority_icon %}`. Low ↓ and normal = are muted, high ↑ is amber, critical ⚠ is red and bold.
- **Equipment status:** `.badge .eq .eq-<status>`, a dot: in use green, in stock blue, in repair amber, retired grey.
- **People:** `.avatar {{ name|avatar_hue }}` with `{{ name|initials }}`. The color comes from the name, so a person looks the same in every list, on the work log and in the profile menu. Sizes: `.avatar-sm` 24px, `.avatar-md` 28px, `.avatar` 32px, `.avatar-nav` 36px, `.avatar-lg` 48px.

### Ticket results

A mark beside plain text. **Ring: the ticket stays open. Filled: final, the ticket is closed.** The text always names the result, so color is never the only sign.

| Result | Mark | Light | Dark |
|---|---|---|---|
| No result yet | Ring | `#64748b` | `#94a3b8` |
| Pending | Ring | `#7c3aed` | `#a78bfa` |
| Sent to repair | Ring | `#2563eb` | `#7aa7ff` |
| Awaiting part / material | Ring | `#b45309` | `#f0a63a` |
| Partially solved | Ring | `#0f766e` | `#2dd4bf` |
| Solved | Filled | `#15803d` | `#4ade80` |
| Unsolved | Filled | `#b91c1c` | `#f87171` |
| Replacement necessary | Filled | `#c2410c` | `#fb8a4c` |

### Ficha sections

Only for the numbered sections of the paper form, in the same order and with the same numbers. The work log and linked tickets are cards.

```html
<div class="ficha">
  <section class="ficha-sec">
    <h2 class="ficha-head"><span class="ficha-num">1</span>Request</h2>
    <dl class="ficha-cells">            <!-- saved details: label above value, two columns -->
      <div><dt>Technician</dt><dd>Ana Lopes</dd></div>
    </dl>
  </section>
  <section class="ficha-sec">
    <h2 class="ficha-head"><span class="ficha-num">4</span>Reason for the request</h2>
    <div class="ficha-body">…</div>     <!-- fields or free text -->
  </section>
</div>
```

The printed form has its own styles (`tickets/print.html`) and stays black on white.

## Don't

- Gradients, colored sidebars, shadows on cards, or cards that move on hover.
- Colored text for decoration, or a result's color for anything but that result.
- Colored backgrounds bigger than a tile or a badge, or a kind's hue on something that isn't that kind.
- Ficha lines outside the ticket page and form.
- Text that only fits in English: Portuguese labels are longer, so check both.

## Before a new screen is done

Check it in light and dark, with both themes, in Portuguese and English, at phone width, and with the keyboard only.
