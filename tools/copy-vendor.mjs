// Copy the browser libraries Noesis uses into static/vendor, so nothing loads from a CDN.
import { copyFileSync, mkdirSync } from "node:fs";

mkdirSync("static/vendor", { recursive: true });
copyFileSync("node_modules/htmx.org/dist/htmx.min.js", "static/vendor/htmx.min.js");
copyFileSync("node_modules/turndown/dist/turndown.js", "static/vendor/turndown.js");
console.log("vendor files copied");
