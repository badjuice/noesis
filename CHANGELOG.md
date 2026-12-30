# Changelog

All notable changes to Noesis. Each version lists what was **Added**, **Changed**, **Removed** and **Fixed**.
Versions follow [semantic versioning](https://semver.org/); the current version is in the `VERSION` file.

## Unreleased

## 0.19.0 — 2026-12-30

### Changed
- **Permissions as switches:** each technician has **See** (log in and see everything), **Add**, **Change** and **Delete** (remove files and links, archive, delete articles, delete all data), each on its own, instead of three fixed levels. Honorary accounts became See and Add; view-only ones See alone. Administrators may always do everything.
- **Preferences → Technicians, roomier:** a card per person with their username, e-mail and last login; a coloured Administrator badge (no longer cut off), a badge for each limited account (such as "Sees and adds"), the switches with what each allows, and the new password in its own part.
- **Preferences groups stand out:** each opens with a band in its own colour across the card. The side menu stays where it is instead of following the page.

### Fixed
- The file fields of **Complete copy** (and of restoring at setup) had a gap to the left of their button.

## 0.18.0 — 2026-12-30

### Added
- **More colour themes:** Ocean, Forest, Sunset, Grape, Graphite, and two fun ones: **Plumber** (a red cap and shirt, blue overalls, gold buttons) and **Hacker** (green on black, in a monospaced font, always dark).
- **AMOLED**, beside System, Light and Dark: dark on true black.
- **Overview chart types,** remembered: opened and closed as **lines, columns or area**; the breakdowns as **bars or rings** (the three largest and the rest); and a new heatmap, **When tickets arrive**, by weekday and hour.
- **Charts in the theme's colours:** each theme has three chart colours, checked for colour blindness and contrast on white, dark and AMOLED black.

## 0.17.0 — 2026-12-30

### Added
- **Overview** (statistics), in the sidebar where "soon" was: for the last 30 or 90 days, 12 months, or everything:
  - open now, opened, closed, median time to close, share solved of those closed, hours logged;
  - opened and closed over time (by week, or by month), with the numbers on hover or as a table;
  - tickets by type of request, department, device type and result;
  - per technician: open now, closed, hours logged; and the tickets open the longest.

  Drawn by the page itself, no chart library; the colours work in light and dark mode. View-only accounts see it too.

## 0.16.0 — 2026-12-30

### Added
- **The work log records changes by itself**, besides the result, the technician and "solves": the ticket opening (and what it follows up), field edits with before → after (long texts only by name), observations, links added and removed (on both tickets, each reading it its own way), files attached, removed and renamed, groups separated, and articles linked and unlinked. The printed form still shows only what people wrote.
- Automatic entries look apart: a coloured icon by kind (result amber, closed green, fields violet, technician blue, links indigo, files teal, articles orange), a lighter row and an "automatic" tag; what people write keeps the avatar, on a plain row with a bar in the app's colour. **Only written** above the log hides the automatic ones (remembered).

### Fixed
- The ticket's jump bar (Form · Files · Work log) is for phones only again; it showed on wide screens too.

## 0.15.0 — 2026-12-30

### Added
- **Ready to be reached from the internet** (Tailscale Funnel; README "From other devices, and from the internet"):
  - Wrong passwords pause logging in: 5 for one username, or 20 from one address, within 15 minutes (`accounts/throttle.py`, kept in the database). While paused the password isn't even checked.
  - `NOESIS_HSTS_SECONDS`, and the usual headers (nosniff, same-origin referrer and opener).
  - `robots.txt` and `X-Robots-Tag: noindex` on everything.

## 0.14.0 — 2026-12-30

### Added
- **View-only access** (`viewer`): sees everything, adds, changes and deletes nothing; only its own preferences, password, sessions and starred tickets change. No reminders (they are added). The add buttons and forms are hidden for it.
- **Preferences → Technicians** (superusers only): everyone who can log in, with when they last did; change another account's access (full, honorary, view only), turn its login off or on, or give it a new password (either ends its open sessions); add a technician. One's own access, and a superuser's, can't be lowered there.

## 0.13.0 — 2026-12-30

### Added
- **Honorary access** (`User.access`): an account that sees everything and adds new tickets, contacts, devices, articles, work log entries, files and links, but doesn't change, archive, remove or delete what exists, and has no import, delete-all or complete copy. Its own preferences, password, sessions, reminders and stars stay its own. The server refuses everything not on the list in `accounts/access.py` (so new actions are closed to it until allowed on purpose); the buttons it can't use are hidden, and Preferences → Security says what the access allows.

### Changed
- **Ticket links:** two tickets can have one link of each kind, so linking as "Solves" no longer replaces a "Follow-up of" link between the same tickets.
- **Loading overlay:** from the moment a page change starts, the page being left can't be scrolled, clicked or typed in (Escape and "Stay on this page" still work). Not for downloads, including the complete copy.

## 0.12.2 — 2026-12-30

### Changed
- The browser tab icon and the installed app's icon are the ticket in purple and gold.

## 0.12.1 — 2026-12-30

### Changed
- **On a phone:**
  - A ticket has a bar under the top bar to jump to the form, the files and the work log (the work log comes after the whole form there).
  - Inventory leaves out the N.º Património column and shows the number under the device instead, so names have room.
  - Ticket titles on the dashboard take two lines instead of being cut.
  - A long press on cut-off text shows it whole (there's no hover with a finger).

## 0.12.0 — 2026-12-30

### Added
- **Complete copy** (Export and import → Complete copy): one .zip with the whole database, accounts and preferences included, and every stored file, to move Noesis to another computer or go back later. Downloading asks for the password (the file holds the password hashes). **Restoring** replaces everything, after a typed word and the password; what was there is set aside first in `restore-old-<when>/` next to the database. A copy from a newer Noesis is refused; an older one is brought up to date. On a new computer, the first-run page can start from a copy instead of a new account. SQLite only.
- **Preferences in groups** with a menu on the side that stays in view and marks the group on screen (a row of chips on a phone): Profile, Appearance and language, Date and time, Phones, and new:
  - **Tickets and lists:** the page the app opens on (after logging in, and from the installed app), the technician of a new ticket (me or no one yet) and its priority.
  - **Security and session:** how long a login lasts on a device (until the browser closes, 1 day … 30 days), how many other devices are logged in, and logging out of them all.
  - **Access from other devices:** the addresses Noesis answers on, with copy buttons, and which can be installed as an app (HTTPS).
  - **Data and backups:** to Export and import.
- The login and first-run pages show messages (after a restore, after logging out of the other devices).
- On a phone: swipe left or right in the viewer for the next or previous file.

### Changed
- **On a phone:** file names get two lines instead of being cut after a few letters; names in table lists wrap; the viewer puts the file's name on its own line above its buttons; no drag grips on touch screens (dragging doesn't work with a finger).

## 0.11.0 — 2026-12-30

### Added
- **Install as an app:** a web app manifest (name, icons, colours, shortcuts), app icons drawn from the logo (`tools/make_icons.py`), and a service worker that keeps only the app's own files and shows an "can't be reached" page without a connection; pages and attached files are never stored by it. Browsers offer to install it when Noesis is served over HTTPS.
- **Loading overlay:** when the next page takes a moment, the page dims and the logo pulses slowly in the middle with "Opening the page…"; after a few seconds it says the connection seems slow, and later offers to stay on the page (Escape too). It replaces the sketch of the page.
- **Avatar styles** (Preferences → Appearance → People without a photo): coloured initials, initials on a gradient, monochrome initials, a generated pattern, geometric shapes or pixel faces, each made from the name so a person always looks the same. A photo still comes first.

### Changed
- **The sidebar on a phone** is a drawer that slides in over the page: a close button, a tap outside, Escape, a swipe to the left or choosing a page closes it; a swipe from the left edge opens it; the page behind doesn't scroll.
- **Faster on a phone:** the file list shows small copies of photos (about 9 KB instead of the whole photo, ~400 KB each: a ticket with 14 photos went from ~4 MB to ~0.1 MB); stored files and profile pictures are kept by the browser instead of being asked for again; pages are sent compressed.

## 0.10.0 — 2026-12-30

### Added
- **Whole text on hover, across the app:** any text cut short with an ellipsis (a file or group name, a ticket title in a list…) shows whole in a small card when the pointer rests on it, in the place where it was cut. Nothing to mark up: it applies wherever text is actually cut.
- **File previews on hover:** resting the pointer a little longer on a file's thumbnail shows a small preview: the picture, the first page of a PDF or of a Word, Excel or PowerPoint file, or the first lines of a text file. The first page is made once with LibreOffice (a few seconds the first time) and kept; it is started as soon as the file is attached. Made to be reused elsewhere (`data-hover-preview`).
- The viewer's filmstrip shows the first page of PDFs and documents as well.

### Changed
- A grouped file's number reads "3 of 14" and comes before its name.

### Removed
- The "Open the file" hint over every file: it got in the way.

## 0.9.0 — 2026-12-30

### Added
- **Collapse all:** with groups in §6, a button by the search collapses every group at once, then reads "Expand all".
- **Viewer, side buttons:** large previous and next buttons on the sides of the file, as well as the ones in the bar and the ← → keys.
- **Viewer, filmstrip:** a row of thumbnails under the file to jump to any of them; the current one is outlined and kept in view. Each thumbnail has its number in the top left corner, over a dark shade so it reads on any picture; files in a group have a line in the group's colour.

### Changed
- **Groups stand out:** each group of files has its own colour (the same ones as the upload dialog), with a bar down its left side, a tinted box and its number in a filled pill. Moving a group recolours them in order.
- The "Group 2 · File 3 of 5" badge is in the group's colour, with the group icon.

## 0.8.1 — 2026-12-30

### Changed
- A grouped file's place ("Group 2 · File 3 of 5") is in an outlined badge, with no fill, so it is easier to spot next to the size and the date.

## 0.8.0 — 2026-12-30

### Added
- **Search the files of a ticket:** a search box above the files in §6 finds them by name, original name, description, tag or group, as you type ("3 of 19"). A group shows with the files that match, and opens if it was collapsed.
- **Cards or a list:** the files in §6 can be shown as cards, as before, or as a compact list, one line a file. The choice is remembered.
- **Collapsing:** §6 and each group of files can be collapsed with the arrow in their header; the app remembers which ones.
- **Group numbers:** groups are numbered in the order they come, and a grouped file reads "Group 2 · File 3 of 5", in the list, in the viewer and in "More info". Moving a group renumbers them.
- The "Back to…" links show the icon of the section they go back to, in its colour.

### Changed
- **Separating a group asks first**, naming the group and how many files it has, as the name and the numbering are lost.
- The date a file was attached follows the numeric date format chosen in Preferences (e.g. 12/30/2026), not the long one.
- The tooltip on a file says "Open the file".

## 0.7.0 — 2026-12-30

### Added
- **Also took part:** a ticket can name other technicians who worked on it, such as an intern, in §1 of the form: pick a contact or type a name and press Enter (a new name is saved to contacts, in the IT office). They show in §1 of the ticket, linked to their contact; the contact's page lists the tickets they took part in; searching a name finds them. In the app only: the printed form keeps its one responsible technician, like the paper. Backups carry them.

## 0.6.1 — 2026-12-30

### Fixed
- A picture is kept as WebP, and its "original name" used to end in .webp; "More info" now shows the name it was attached with (e.g. `photo.jpg`).

## 0.6.0 — 2026-12-30

### Added
- **Names for groups of files:** when several files are attached, each group can be given a name ("Photos of the fault") right in the dialog; the pencil on a group changes its name, and its tag, later. A group without a name is still shown as "Group of N files". The name shows in the group's header, in the viewer and in "More info", and backups carry it.

## 0.5.1 — 2026-12-30

### Fixed
- "More info" showed a PDF's program with its brackets escaped and cut short ("\\(https://…\\"); it now reads as the PDF says.

## 0.5.0 — 2026-12-30

### Added
- **Order of the files:** a ticket's files and groups, and the files inside a group, move by dragging their grip (or with ↑ ↓ on it from the keyboard); the order is saved as it changes and the numbers in a group follow it. New files go on top, in the order they were chosen.
- **Names and descriptions of files:** the pencil on a file changes its name (the extension stays) and adds a description, shown under the name; downloads use the new name. The original name is kept, and shown under "More info".
- **Several files at once, grouped as wanted:** the dialog lists the files, in an order that can be dragged; tick some and "Group the ticked ones" makes a group (as many groups as wanted), the others go on their own, or "All in one group". Each can be renamed and described before attaching.
- **More info in the viewer** (the ⓘ button, or I): a panel beside the file with its names, description, kind, size, when and by whom it was attached, its ticket and place in a group, its tag, and what the file says about itself: a picture's size and camera, a PDF's pages and the program that made it, a video's length. It stays open from file to file.
- **Linked tickets at the top** of a ticket, as badges, read the right way from each side ("Solves T-0014" on one, "Solved by T-0055" on the other). Each kind of link has its own icon: the link with a tick for "solves", an arrow for "follow-up of", two sheets for "duplicate of"; also in the list and in the menu that adds a link.
- **Credits** page (sidebar, beside the version, and the profile menu): who made Noesis, with links to GitHub and the site, the licence, where the data lives, and what Noesis is built with.
- Each file shows when it was attached. Backups carry the names, descriptions and order of files.

### Changed
- The outdated-value badges keep their stripes in a band on the left, so the text sits on a plain tint and reads clearly.
- **Preferences:** the Save bar stays in view at the bottom of the screen and says when there are unsaved changes.
- Each field of "More filters" has its icon, and "Clear filters" is a small button with an icon, like the others.

## 0.4.0 — 2026-12-30

### Added
- **Groups of files:** choosing or dropping several files at once asks whether they go **as a group** or **one by one**. A group stays together in one box, its files numbered in the order they came ("File 2 of 3"), also in the viewer; "Separate" makes them single files again. The signed form's box takes several files too (the pages of a scan).
- **File tags:** a file, or a group, can carry a tag such as "Invoice" or "Before the repair", a badge like the signed form's, in a colour of its own. A new tag gets a colour far from the other tags', or one picked from the swatches; a tag made once is offered again everywhere. Tags can be chosen when the files are attached, and changed or taken off later. Backups carry them.
- **Word, Excel and PowerPoint files open in the viewer** (.docx, .xlsx, .pptx, the older .doc/.xls/.ppt and the OpenDocument ones), shown as a PDF that LibreOffice makes from them the first time; the Docker image includes LibreOffice for this. GIFs play, as before.

### Changed
- **More filters** on the help desk: the panel opens right under its button (the count, sort and view moved to a row after it), with a notch pointing at the button, a heading and a × to close it; the open button is tinted like the panel's outline and its chevron turns.
- The help desk's result filter starts at "Any status" ("Qualquer estado") instead of "Any result".
- §6 Signatures and files says what it holds: the signed form and the ticket's other files (and, once closed, that only the signed form can still be added).
- **What changed since a ticket:** resting the pointer on the clock beside a marked value (or on the gap before it) fades the value into the other one, in the same place, instead of showing it in a hint. The text itself isn't the target, so links and copy buttons in e-mails and phones work as before. A tap or the keyboard does the same.
- The notice that details changed comes before the form instead of inside it, and "On this ticket" / "Now" is one switch instead of two buttons.
- **Switches** for things that are on or off: the text editors' Plain text / Markdown view, "Show archived" on contacts and inventory, and the phone preferences.

### Fixed
- After adding a work log entry in the Markdown view, the editor kept showing the text that had just been sent.

## 0.3.0 — 2026-12-30

### Added
- **Country code on extensions** (Preferences → Phones): with the prefix shown, extensions can read (+238) 333 40 99, and copy that way too.
- **What changed since a ticket:** when the linked contact or device has changed since a ticket recorded it (a new department, another number, a corrected model), the ticket says so above the requester and marks each such value with an icon and a striped badge. The ticket keeps what it recorded; a toggle switches between "On this ticket" and "Now", and resting the pointer on a marked value shows the other one. The choice is remembered.
- **File viewer:** attached files open over the page instead of in a new tab: PDFs, pictures, videos, sound and text files. ← and → step through the ticket's files; Download and "open in a new tab" are at the top. Files linked in saved text open the same way. Other kinds (Word, Excel…) offer a download for now; support is added as they turn up.
- **"Solves" link between tickets:** linking a ticket as "Solves T-0014" closes T-0014 as solved, back-dated to when this ticket was closed (today, if it is still open); both work logs say so. A ticket already closed is only linked. It asks first.
- **Phone prefix** (Preferences → Telefones): the prefix in front of the extensions, such as 333, filled in for new contacts; each contact keeps its own (on its form). A switch shows extensions as the whole line (333 40 99) or alone (4099); with a prefix, tapping an extension dials the direct line and its copy button copies the whole line (333 40 99). A direct line typed in full (333 4099) is filed as the extension, using the contact's prefix. Backups and spreadsheets carry it.
- **Sorting the cards:** with cards, a "Sort by" field (code, opened, last updated, summary, requester, technician, priority, result for tickets; name, department, office, open tickets, last updated for contacts; type, brand and model, N.º Património, location, user, status, last updated for equipment) and a button for ascending or descending. Contacts and inventory have it in the table view too. Each list remembers its sort, and accents don't change the order ("Élio" comes with the E's).
- **List or cards:** the help desk, contacts and inventory can each be shown as a table or as cards (the switch is beside the search); each list remembers the last choice.
- **Language flags** beside Português and English in the preferences.
- The technician's photo beside their name in "Trabalho recente" and in the help desk list.
- **Ticket previews:** resting the pointer on a link to a ticket (its code, a row, a mention) shows it at a glance: result, priority, summary, the start of the description, requester, device, technician, dates and last update.
- **A logo:** a pixel-art ticket in the sidebar, on the sign-in page and on error pages, that turns now and then and catches the light (still when the system asks for less motion). The browser tab shows it too.
- **Keyboard shortcuts:** `/` or Ctrl+K searches, **N** opens a new ticket, **G** then a letter goes to a page (G A the help desk, G B the knowledge base, G C contacts, G I the inventory…), and **?** lists them all (also in the profile menu). In text: Ctrl+B, I, E (code), K (link), Ctrl+Shift+X (strikethrough), Ctrl+Shift+1/2/3 (headings), Ctrl+Shift+8/7/9 (bulleted, numbered and check lists), Ctrl+Shift+. (quote), Ctrl+. (switch view) and Ctrl+Enter (save), in both views. ⌘ instead of Ctrl on a Mac.
- **Hints on hover:** buttons show what they do and their shortcut when the pointer rests on them, or when the keyboard reaches them.
- **Live Markdown view:** the **Markdown** view of every text editor is now a live preview you type into, like Obsidian: typing "- " draws a bullet, `# ` a heading, `- [ ] ` a checkbox, and so on. The line the cursor is on shows its marks, so `- [ ]` can be turned into `- [x]` by hand; the checkboxes can also be clicked. **Texto simples** shows the Markdown itself. Both edit the same text.
- **More Markdown:** three heading sizes (the heading button steps through them), horizontal lines (`---` or `***`), ~~strikethrough~~ (button and Ctrl+Shift+X), and code blocks with a language (```` ```python ````), coloured, with a **Copy** button.
- Links to tickets and articles show as **badges**.
- **Pictures** in text show as thumbnails; a click opens them whole.
- **Size limit** for files attached in text (10 MB each by default, `NOESIS_UPLOAD_MAX_MB`): the editor says so, and refuses a larger file at once.
- **Alias** for equipment, such as "Computador de Reuniões": shown instead of brand and model, and found by search and the device filter.
- **Loading:** a bar along the top while a page loads, and a sketch of the page coming when it takes a moment. Lists fade while filters refresh.
- **Error pages** for a missing page (404), a refused one (403), a bad request (400) and a server error (500), with a button back to the start page.
- **Personal devices:** equipment can be marked as belonging to the person who uses it, not the institution, on the equipment form and on the ticket form. The ticket, the printed form, the inventory and the contact's equipment show it.
- **Sorting:** click a heading of the help desk list (code, summary, requester, technician, priority, result) to sort by it; click again to reverse. The newest tickets come first otherwise.
- **Priority filter** under "More filters".
- Dropdowns with icons open a list that shows every option's icon (result dot, priority arrow, equipment type…), not only the chosen one.
- **Correcting closed tickets:** editing a contact or a device offers "Also correct the closed tickets", for fixing a mistake such as a misspelt name. Without it, closed tickets keep what they had, as before.
- **Export and import** (profile menu): contacts, inventory, tickets, the knowledge base and your reminders, each on its own or all together.
  - A **backup (.zip)** holds everything, attached files and images included, and imports back into Noesis. Before anything is saved, a preview shows what the file adds and what is already there; only new records are added (same ticket number, contact name, article title, N.º Património or serial number are left alone). Kinds of data can be unticked in the preview.
  - A **spreadsheet (.xlsx)** with one sheet per kind of data (tickets also get a work log sheet), for reading or sharing. Contacts and inventory can be imported from a spreadsheet (.xlsx or .csv), with column names in Portuguese or English.
  - `manage.py noesis_export` and `noesis_import` do the same from the command line, for scheduled backups.
- **Date and time preferences** (Preferences → Date and time): date as 21/12/2026, 12/21/2026 or 2026-12-21, time as 14:30 or 2:30 PM, and the week starting on Monday or Sunday. Dates across the app and in the date pickers follow them; the printed form keeps dd/mm/yyyy.
- **Date picker** on every date and time field, in your format and language, with an **Agora** / **Hoje** button.
- **Two views in every text editor:** **Texto simples** shows the text with its Markdown marks; **Markdown** shows it as it will look, and you can type, use the toolbar and tick checklist boxes there too. Both change the same text, and the view you chose last opens next time. Text that is only looked at in the Markdown view is saved exactly as it was.
- **Refer to articles** from any text (description, observations, work log, notes): the **#** button lists articles as well as tickets, and puts in a link to the article.
- **Delete all data** (Export and import page): deletes every ticket, contact, device, article and your reminders, with their attached files, to start again after trying the app out. It asks you to type APAGAR and your password, then confirm once more; accounts, preferences and profile photos stay, and the page offers a backup first.
- **Profile photo crop:** a chosen photo opens in a square crop (drag, zoom), with a preview of the round avatar. The file's name isn't shown, and the photo is stored as a 512 px square.

### Changed
- **Contacts list:** phone numbers line up on the right (so 333 40 23 and (+238) 972 67 32 end together), and the copy buttons of phones and e-mails each sit in a column of their own.
- **Dashboard:** "See all" and "New" in the cards' headings are outlined in the link colour and fill on hover; the results in "My open tickets" sit in one column, so their dots line up.
- **Result changes in the work log** say what the result was and what it became: "Result changed: **Partially solved** → **Pending**", "Ticket closed: **Pending** → **Solved**". Earlier entries learn their previous result from the entry before them.
- **Attaching files to a ticket** (§6 Signatures and files): two clear boxes, "Attach the signed form" and "Attach other files". Choosing a file sends it at once (no separate button), several files can go together, and files can be dropped on a box. The list shows a thumbnail or an icon per file, a Download button and the signed form's badge.
- **Cards line up:** every card of a list has the same rows in the same places, whatever is filled in; an empty one shows "—".
- **Switching between list and cards no longer moves the page:** the help desk's "Sort by" stays in the toolbar in both views, and the results start at the same height.
- **Search boxes fit their hint:** the search at the top is wider, and the list searches (help desk, contacts, inventory) have room for theirs. Where a box is too narrow, as on a phone, it shows a short hint ("Pesquisar…") instead of a cut one. "Mais filtros" uses three columns only on wide screens.
- The menu links no longer show hints; the search box's hint shows both "/" and Ctrl K.
- **Copy buttons** are outlined and in the link colour, filled when the pointer is on them, so they are easy to spot.
- **Contacts and inventory lists:** the search and filters stay at the top of the screen while the list scrolls, with the column names right under them; the help desk list keeps its column names in view too. The top bar is solid, so nothing shows through it.
- **Inventory:** each equipment type is a badge in its own colour (desktop, laptop, printer…), with "pessoal" as a badge too, and one icon per item; every detail stays on one line.
- The logo's shine crosses the whole ticket in one go before the turn, and the two never overlap. Its loop keeps time across pages instead of starting over on each one.
- The toolbar's link button is called **Adicionar link**.
- Back links say where they go: **Voltar aos Contactos**, **Voltar à Assistência**, **Voltar ao ticket T-0049**…
- The contacts list keeps every detail on one line (long ones are cut short, with the whole text on hover) and never needs scrolling sideways.
- **Copy buttons** beside phone numbers and e-mails on the contacts list, a contact's page and the ticket's requester.
- **Phones, e-mails and links in forms:** the primary phone or e-mail is picked with a radio button (one per list), and a row is removed with a bin button instead of a checkbox. A saved row is struck through until the form is saved and can be kept again; a new row just goes.
- Attaching a file to a ticket: **Anexo** or **Ficha assinada** are two choices side by side, instead of a checkbox.
- Archive and Restore have icons, and removing a file is shown in red, like the other removals.
- **Dashboard:** each card carries a hint of its colour.
- **Icons beside every field** on the ticket, contact and equipment forms and on their pages: the same icon for the same detail everywhere (a phone for phones, a pin for locations, a barcode for N.º Património…). Ticket fields copied from a contact or a device use that contact's or device's icons.
- **Brand and model** are told apart wherever a device is listed: the brand as a small label, the model in bold. On a ticket they are separate fields, with the device's alias when it has one and a link to it in the inventory.
- A ticket shows when it was **last updated** (and by whom, when it was a work log entry), above the work log.
- Each **priority** has its own colour: low blue, normal green, high amber, critical red.
- **Contacts** say what each detail is: the role, department and office are labelled on the contact's page, and in the list the role and office have icons, with the column headings naming them.
- **Remove photo** (Preferences) is a button, with "Keep the photo" to undo, instead of a checkbox. The photo there has the same ring as in the sidebar.
- Text boxes can't be shrunk below a few lines.
- The "em breve" badge has a lock.
- Phone numbers are shown as people read them: **(+238) 991 23 45**. A direct line made of 333 and an extension (333 4099) is saved as the extension **4099**; existing numbers were converted.
- A ticket's **Localização / Gabinete** is where the work was done. Picking a saved device no longer replaces what was typed there, and moving the device later doesn't change it.
- The quick filters on the help desk list (All, Mine, Open…) have icons, and the date filters show a calendar.
- Ticket form: **Abertura** and **Conclusão** are each a date and a time side by side, with one **Agora** button for both. The intervention date became the conclusion date; the start time is gone, since the opening says when work began. Older backups import their intervention date as the conclusion date.
- **Recent work** and the work log describe what the app did in plain words, in your language: "Resultado alterado para A aguardar peça / material", "Ticket fechado: Resolvido", "Atribuído a Rui Monteiro". Earlier entries are converted.
- The equipment section of the ticket form no longer says "(optional)".
- The date and time format options are written as patterns (dd/mm/aaaa, mm/dd/aaaa, aaaa-mm-dd, hh:mm, hh:mm AM/PM) with an example beside each, so 12/11 can't be read the wrong way.
- The profile photo in the sidebar has a thin ring around it.
- **Articles** no longer have a type of request or equipment models: tags do both jobs. What those fields held became tags when updating, and old backups import them as tags. An article is suggested on a ticket when one of its tags appears in the ticket (summary, description, equipment, type of request), or when its title shares words with the ticket's summary.
- **More icons:** every search box has a magnifier; dropdowns show a mark for the chosen value (priority arrow, equipment type, type of request, result dot, technician, language); the ticket's numbered sections and other section titles have icons.
- **Colors and icons** say what things are at a glance. Each part of the app has its own color and icon, the same in the sidebar, page titles, the dashboard and search. Equipment shows its type (desktop, laptop, printer…), tickets show the type of request beside the summary, priority has an arrow (high in amber, critical in red), equipment status has a colored dot, and people get their initials on a color of their own, the same everywhere.

### Fixed
- The short search hints showed even where the full one fits (the width was measured wrong in Firefox).
- After editing something, going Back could show the page as it was before (a renamed contact still had the old name) until the page was opened again. Pages are now always loaded fresh.
- **Add phone**, **Add e-mail** and **Add link** kept adding blank rows. While a row is still blank, the button now takes you to it instead of adding another.
- A form sent from an out-of-date page (left open across a login, logout or restart, or sent again with the back button) showed Django's bare "Forbidden (403)". It now shows a "Page expired" page with a button to open the page again; a login sent again while already signed in just goes on into the app; an out-of-date HTMX action reloads the page.
- Noesis's cookies have their own names (`noesis_session`, `noesis_csrftoken`), so another app running on the same computer can no longer overwrite them and break every form. Everyone is signed out once after updating.
- **Two numbers in one box** ("4009 / 4015", "4009, 4015", "4009 ou 4015") on a ticket now show as separate numbers, each with its own link and copy button; e-mails too. Saving the contact from the ticket files each number in its own row, and a contact's phone row now takes one number.

## 0.2.1 — 2026-12-18

### Added
- Checklist boxes in saved text can be ticked and unticked with a click (or Space), which changes the `- [ ]` / `- [x]` in the text: open tickets' description and work log, articles (kept in their history), your reminders, and contact and device notes. Closed tickets stay as they are.
- The search box at the top finds articles, contacts and equipment as well as tickets. Results drop down as you type (arrows to pick, Enter to open, Escape to close), and Enter without picking opens a results page with every kind. Typing a ticket code such as T-0003 and pressing Enter opens that ticket. Press `/` anywhere to jump to the search box.
- The technician can be changed right on the ticket page, in section 1: "Assign to me", "Unassign", or a list of technicians when there is more than one. Each change is noted in the work log ("Technician → Ana"), also when made in the edit form.

### Fixed
- On a phone, a long requester name made the dashboard wider than the screen.
- On the ticket list and the knowledge base, every sidebar item showed the reminders badge with the number of results.

## 0.2.0 — 2026-12-18

Completes the v0.2 "Knowledge" step of the roadmap.

### Added
- Formatting toolbar on every Markdown field: heading, bold, italic, bulleted, numbered and checklist lists, quote, code, link, ticket mention and attach file. Buttons take their markers off when pressed again, and Ctrl+Z undoes them.
- Shortcuts in Markdown fields: Ctrl+B, Ctrl+I, Ctrl+K (⌘ on a Mac), and Ctrl+Enter to save. Enter carries a list on (numbers count up, a ticked box comes back unticked); Enter on an empty item ends the list. The toolbar is one Tab stop, with the arrow keys moving between buttons.
- Checklists ("- [ ] to do", "- [x] done") show as boxes.
- "Mention a ticket" searches tickets and inserts `#T-0001`. A mention shows the ticket's summary when the pointer rests on it.
- "Mentioned in" on the ticket page: other tickets (description, observations, work log), articles, contact and device notes, and your reminders that mention it.
- Reminders: notes to yourself for a date and time, optionally about a ticket. Quick choices (in an hour, tomorrow 08:00, Monday 08:00, in a week), done, "Snooze" to tomorrow at the same time, edit and delete. Each person sees only their own.
- "Remind me about this ticket" on the ticket page; without text, the reminder shows the ticket.
- The sidebar shows how many reminders are due. The dashboard lists them, followed by the next ones, and the starred tickets.
- Contact and device notes use the Markdown editor.
- Knowledge base: articles with Markdown text, a type of request, equipment models, tags and sources. Search and tag filters on the list.
- "Turn into article" on every ticket: starts an article with the ticket's problem, its work log steps and its observations, and links the ticket.
- The ticket page lists its articles and suggests up to three that might help (same equipment model first, then the same type of request), each one link away.
- Article history: every saved version, with who saved it and when, and "Bring this version back".
- Screenshots and files pasted into an article belong to it.

### Changed
- Headings, quotes, images and tables written in Markdown now have their own styles everywhere.
- A `#T-0001` mention of a ticket that doesn't exist stays plain text instead of a broken link.

## 0.1.5 — 2026-12-18

### Added
- `DESIGN.md`: the design language (colors, type, spacing, components, and what to avoid). New screens follow it.
- The Geist and Geist Mono fonts are bundled with the app.
- Ticket form: the saved-contact search lists your contacts as soon as you click into it; typing narrows the list.
- Ticket form: typing the name of a saved contact links that contact and fills in the rest, instead of saving the person twice. If the typed details differ, the form asks which to use.
- Picking a device also fills in the person who uses it, when no requester was entered yet.
- Department, role, office, brand, model, operating system and location suggest values used before. Choosing a known model fills in its brand and type.
- "Reuse text" on the work log and the observations: insert something written before, with tickets of the same type first. Observations also offer this ticket's own work log.
- Observations can be written beside the result on the ticket page.
- Ticket list: "More filters" for requester, equipment (N.º Património, serial number or model), technician and the date a ticket was opened. The number of filters in use shows on the button, and the panel stays open while any is set.
- Ticket list: the number of matching tickets, and "Clear filters" whenever anything is filtered.
- Contact and device pages link to the ticket list filtered to that person or device.

### Changed
- New look across the app: neutral white / grey (or near-black) screens with thin borders, where the theme's blue marks the main button, links and focus. Design tokens use shadcn/ui names.
- The ticket page and ticket form show their numbered sections as ruled boxes, like the paper *Ficha de Assistência Técnica*. The requester section now labels each detail.
- Ticket results are a colored mark beside plain text: a ring keeps the ticket open, a filled dot is final.
- The smallest text is 13px.
- The technician filter appears only when there is more than one technician; "Mine" and "Unassigned" already cover one.
- The printed form follows the official paper form: two even columns, light blue section bars (printed even when the browser skips backgrounds), serif type, and lines to fill in by hand where a date, time or name is missing.
- Portuguese names now match the paper form: "Parcialmente resolvido", "Encaminhado para reparação", "A aguardar peça / material" and "Acesso".

### Fixed
- "My open tickets" on the dashboard lists the most urgent first; Critical used to come last.
- Printed form: a section heading no longer ends a page, and the signatures always stay together, with the N.º Ficha beside them.

### Removed
- The color stripe in the sidebar (it stays on the login page) and the second "New ticket" button on the Help desk page.

## 0.1.4 — 2026-12-17

### Changed
- The in-app "What's new" page groups each version's notes into Added, Changed, Removed and Fixed, each with its own icon and color. All earlier entries were sorted into these groups.

## 0.1.3 — 2026-12-17

### Changed
- The light / dark button left the top bar. Preferences now shows the color theme (with its colors) and Light / Dark / System as switch buttons that apply and save straight away.

## 0.1.2 — 2026-12-17

### Added
- Log in with your e-mail address as well as your username.
- Profile menu at the bottom of the sidebar: Preferences, Change password, What's new and Log out.
- `seed_demo --username --email --password` creates the demo data under your own login.
- `.gitattributes` keeps LF line endings, so the Docker entrypoint works when built from a Windows checkout.

### Changed
- SVG icons everywhere instead of emoji; the light / dark button shows a moon or a sun.
- The color theme is chosen in Preferences only; the Flag / Logo switch left the top bar.
- Log out moved from the top bar into the profile menu.
- Status badges share one style with a color per result: open results are tinted, final results (Solved, Unsolved, Replacement necessary) are solid. Status colors no longer change with the theme.
- Back links, action links and buttons next to inputs use the same button styles; file inputs are styled.
- Messages after an action are colored (green for success, red for errors).
- The sidebar is wider and the work log column has a fixed width.

### Fixed
- Sidebar items and their "em breve" badges no longer wrap or overflow.
- On the ticket list every sidebar item looked selected.
- Buttons with longer Portuguese labels no longer break onto two lines.

## 0.1.1 — 2026-12-17

### Added
- "What's new" page inside the app (click the version number at the bottom of the sidebar): a short, plain-language summary of each version in Portuguese and English. The entries live in `common/whatsnew.py`; this file stays the full technical list.

## 0.1.0 — 2026-12-17

First working version of the real app.

### Added
- Real application (Django 5.2 + HTMX), replacing the proof of concept as the main code.
- First-run setup screen that creates the admin account; login and logout for everything else. Password change in Preferences.
- Settings from environment variables (`NOESIS_*`, see `.env.example`). The database, uploaded files and the secret key live in one data folder (`NOESIS_DATA_DIR`). SQLite by default, PostgreSQL with `NOESIS_DB=postgres`.
- Docker: two-stage `Dockerfile` (Node builds the CSS, Python runs the app with gunicorn), `docker-compose.yml` with one data volume, database migrations on start, `/healthz` health check.
- Dashboard: open, unassigned, awaiting part and "needs signed form" counts; my open tickets; average time to close; recent work.
- Tickets that mirror the paper *Ficha de Assistência Técnica*: N.º Ficha (`T-0001`, next number filled in; left blank it takes the next free one), N.º de Ordem, dates and times, priority, technician, requester and equipment sections, type of request, result and observations.
- Result statuses: Pending, Sent to repair, Awaiting part / material and Partially solved keep the ticket open; Solved, Unsolved and Replacement necessary close it, after a confirmation. Closed tickets are read-only and never reopen.
- Ticket list filters: All, Mine, Assigned, Unassigned, Starred, Open, Closed, Needs signed form; filter by result (or "no result yet"); search by code, summary, requester, department, N.º Património, serial or N.º de Ordem.
- Stars on tickets, per technician.
- Work log per ticket: Markdown entries with time spent; entries can be edited while the ticket is open and keep their old text in a history. Results are logged automatically.
- Ticket links (follow-up, related, duplicate). "New related ticket" copies the details and links the new ticket to the old one.
- Printable form (A4, always in Portuguese) with every section ticked, the work log, and blank signature boxes for the requester, the technician and the head of IT. Print it or save it as PDF from the browser.
- Signed form: after closing, a scan or photo of the signed paper can still be attached; the "Needs signed form" filter lists closed tickets without one.
- Contacts: list with search and open-ticket counts, detail page with the person's tickets and devices, edit form with any number of optional typed phone numbers and e-mails (one primary of each), archive and restore.
- Inventory: list with search and type / status filters, detail page with ticket history and useful links, edit form (operating system only for desktops and laptops), archive and restore.
- Ticket form pickers: search saved contacts and inventory as you type; picking one fills the section and links the record. The requester's own devices are listed first.
- "Save to contacts" and "Track in inventory" checkboxes, both ticked by default: requesters and devices typed by hand become records when the ticket is saved. A device whose N.º Património or serial number is already in the inventory is refused, with a button to use the existing record.
- Closed tickets keep the requester and equipment details from when they closed; open tickets follow edits to the contact or device.
- "New ticket" buttons on contact and device pages start a ticket with that person or device filled in.
- Markdown editor with Write / Preview, `#T-0001` links, paste or drop of screenshots and files (uploaded and inserted), and rich-text paste (web pages, Word, e-mail) converted to Markdown.
- Attachments: images converted to WebP when that makes them smaller, identical files stored once, files only served to logged-in users. Upload limit `NOESIS_UPLOAD_MAX_MB` (default 10 MB).
- Portuguese and English. Each technician picks one in Preferences; otherwise the server default (`NOESIS_LANGUAGE`, Portuguese) applies. `tools/messages.py` extracts and compiles translations without needing GNU gettext.
- Preferences: name, e-mail, profile picture, language, color theme and light / dark / system mode. The theme buttons in the top bar save the choice to your account.
- Development demo data: `manage.py seed_demo` fills an empty database with fictional records (only with `NOESIS_DEBUG=1`).
- 32 automated tests (`manage.py test`).

### Changed
- Compared with the proof of concept: the confirmation before closing is a styled dialog instead of the browser's box, and the theme is saved per account instead of per browser.

### Fixed
Problems found while testing this version, fixed before release:
- The duplicate check let the same device in twice when its N.º Património was typed in lower case (`cms-0087` vs `CMS-0087`). Codes and serial numbers are now stored trimmed and in capitals and compared without regard to case.
- The production static-files build failed on the Tailwind source file; only built files are published now.
- The closing confirmation appeared in the top-left corner instead of the middle of the screen.
- The app followed the browser's language (English on an English PC) instead of the Portuguese default.

## 0.1.0-poc — 2026-12-16

### Added
- Two proofs of concept with the same screens: `poc-django` (Django + HTMX + Tailwind) and `poc-react` (React + Vite + Tailwind).
- Screens: dashboard (stat cards, my open tickets, reminder card, recent work), ticket list (All / Mine / Assigned / Unassigned / Starred / Open / Closed filters, search by code, title or requester, star toggle), ticket page (form sections 1–6, result select split into open and final statuses, confirmation before closing, read-only once closed, work log with Markdown Write / Preview and time spent).
- Operating system shown only for desktops and laptops.
- Two color themes (Cape Verde flag, Município do Sal logo) with light and dark modes, saved per browser.
- Fictional sample data shared by both versions.

### Fixed
- Django PoC: opening the Preview tab no longer clears the work log text you were writing.
- Ticket codes no longer wrap onto two lines in the ticket list.
