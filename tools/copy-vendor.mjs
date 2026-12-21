// Copy the browser libraries Noesis uses into static/vendor, so nothing loads from a CDN.
import { copyFileSync, mkdirSync } from "node:fs";

mkdirSync("static/vendor", { recursive: true });
copyFileSync("node_modules/htmx.org/dist/htmx.min.js", "static/vendor/htmx.min.js");
copyFileSync("node_modules/turndown/dist/turndown.js", "static/vendor/turndown.js");
// Date and time picker (MIT). Styled in static/src/app.css (.flatpickr-*), with its Portuguese words.
copyFileSync("node_modules/flatpickr/dist/flatpickr.min.js", "static/vendor/flatpickr.min.js");
copyFileSync("node_modules/flatpickr/dist/flatpickr.min.css", "static/vendor/flatpickr.min.css");
copyFileSync("node_modules/flatpickr/dist/l10n/pt.js", "static/vendor/flatpickr-pt.js");
// The latin files cover Portuguese and English.
copyFileSync("node_modules/@fontsource-variable/geist/files/geist-latin-wght-normal.woff2", "static/vendor/geist.woff2");
copyFileSync("node_modules/@fontsource-variable/geist-mono/files/geist-mono-latin-wght-normal.woff2", "static/vendor/geist-mono.woff2");
console.log("vendor files copied");
