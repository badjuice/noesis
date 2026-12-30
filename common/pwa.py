"""Installing Noesis as an app (a "progressive web app"): the manifest, the service worker and the page shown
without a connection.

Browsers offer "Install" (Chrome, Edge, on Android, Windows, macOS, Linux) or "Add to Home Screen" (Safari) for
a site with a manifest, icons and a service worker, served over HTTPS (or from localhost). Over plain http on
another address the manifest still gives the home-screen shortcut its name and icon, but there's no install.

The service worker keeps only the app's own files (static/: styles, scripts, icons), which have their content
in their names, and the offline page. Pages and attached files are never stored by it: they hold people's
details, and should always be fresh.
"""
from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.cache import cache_control


@login_not_required
@cache_control(max_age=3600)
def manifest(request):
    """The web app manifest: name, icons, colours, and how it opens."""
    language = translation.get_language_from_request(request)
    with translation.override(language):
        data = {
            "id": "/",
            "name": "Noesis",
            "short_name": "Noesis",
            "description": _("Help desk, knowledge base, inventory and contacts of an IT office."),
            "lang": language,
            "start_url": "/?source=app",
            "scope": "/",
            "display": "standalone",
            "display_override": ["window-controls-overlay", "standalone"],
            "orientation": "any",
            "background_color": "#f4f6fb",
            "theme_color": "#003893",
            "categories": ["productivity", "business"],
            "icons": [
                {"src": static("img/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
                {"src": static("img/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
                {"src": static("img/icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
                {"src": static("img/favicon.svg"), "sizes": "any", "type": "image/svg+xml", "purpose": "any"},
            ],
            "shortcuts": [
                {"name": _("New ticket"), "url": "/tickets/new/", "icons": [{"src": static("img/icon-192.png"), "sizes": "192x192"}]},
                {"name": _("Help desk"), "url": "/tickets/"},
                {"name": _("Knowledge base"), "url": "/kb/"},
            ],
        }
    response = JsonResponse(data, json_dumps_params={"ensure_ascii": False})
    response["Content-Type"] = "application/manifest+json"
    return response


SERVICE_WORKER = """// Noesis service worker (common/pwa.py). Keeps only the app's own files and the offline page.
const VERSION = "%(version)s";
const CACHE = "noesis-" + VERSION;
const OFFLINE = "/offline/";
self.addEventListener("install", (ev) => {
  ev.waitUntil(caches.open(CACHE).then((c) => c.addAll([OFFLINE, %(precache)s])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (ev) => {
  ev.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith("noesis-") && k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (ev) => {
  const req = ev.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith("/static/")) {
    // Named after their content: a kept copy is never out of date.
    ev.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }
      return res;
    })));
    return;
  }
  if (req.mode === "navigate") {
    // Pages always from the server; without a connection, a page that says so.
    ev.respondWith(fetch(req).catch(() => caches.match(OFFLINE)));
  }
});
"""


@login_not_required
@cache_control(no_cache=True)
def service_worker(request):
    precache = ", ".join(f'"{static(p)}"' for p in ("build/app.css", "img/icon-192.png", "img/favicon.svg"))
    response = HttpResponse(SERVICE_WORKER % {"version": settings.VERSION, "precache": precache},
                            content_type="text/javascript")
    response["Service-Worker-Allowed"] = "/"
    return response


@login_not_required
def offline(request):
    """Shown by the service worker when a page can't be reached."""
    return render(request, "offline.html")
