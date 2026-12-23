# To do

- [x] **Assign / unassign a technician from the ticket page.** Section 1 of an open ticket has "Assign to me" and "Unassign" (or a list of technicians when there is more than one). Each change is logged in the work log ("Technician → Ana"), also when it is made in the edit form. Closed tickets keep their technician.
- [ ] Maybe: the same quick assign from the ticket list.

## Search

Decided 2026-12-21. No Elasticsearch: at this size (well under 100,000 tickets even after years) the database does the job.

- [ ] **Search operators and fields.** A small parser in Python that turns the search box text into one database filter, the same on SQLite and Postgres. No new software.
  - `AND` (the default between words), `OR`, `NOT` or `-word`, and `"exact phrase"`.
  - Fields: `id:432` (or `T-0432`), `tech:ana`, `status:pendente`, `dept:urbanismo`, `requester:marta`, `model:optiplex`, `asset:CMS-0110`, `tag:impressora`, `before:2026-06-01`, `after:…`.
  - Accept the Portuguese names too (`técnico:`, `estado:`, `departamento:`…).
  - Used by the top bar and the search page; an unknown field is searched as plain text, never an error.
  - A short help line or popover on the search page showing the syntax.

- [ ] **Accents don't matter.** á, à, ã, â (and é, ê, í, ó, ô, õ, ú, ç…) all count as the plain letter, upper or lower case: "solucao" finds "solução", "AGUA" finds "água".
  - Done at search time, with no extra stored "search text" field.
  - Both sides must be stripped: the typed words in Python, and the stored text in the query. Removing accents from the typed words alone isn't enough, because "solucao" would still not match "solução" in the database.
  - SQLite: register an `unaccent()` function (lowercase + remove accents) when the database connection opens (`connection_created` signal, `create_function(..., deterministic=True)`), and compare `unaccent(column) LIKE unaccent('%word%')`. This also fixes SQLite only ignoring case for plain English letters.
  - Postgres: the built-in `unaccent` extension (`__unaccent__icontains` in Django).
  - Apply it to every list search (tickets, articles, contacts, inventory) and the top bar.

- [ ] Later, not a priority: **typos still find results** ("impresora" → "impressora").
  - Lightest first: when a search finds nothing, suggest "Did you mean …?" by comparing the words against titles, names and models already saved (Python `difflib`, or the small `rapidfuzz` library).
  - Postgres: the `pg_trgm` extension ranks by similarity.
  - Only if those fall short: Meilisearch or Typesense (one small extra service that has to be kept in sync), never Elasticsearch.
  - SQLite FTS5 or Postgres full-text search if searching ever gets slow, or results need ranking best-first.

## Inventory

- [ ] Later: **peripherals.** A way to record the mouse, keyboard and other devices that go with a desktop PC (sometimes a laptop). They usually belong to the same person who uses the PC, so they could be listed on that PC's page and follow it when it changes hands. How to model them is still open: their own equipment type linked to the PC, or a simple list on the PC.
