from django.utils.cache import add_never_cache_headers


class FreshPagesMiddleware:
    """Pages are always asked from the server, also when going Back.

    Without this the browser shows its saved copy of a page visited before (the back-forward
    cache), with the details as they were then: a contact renamed a minute ago still had the
    old name. It also keeps people's details out of the browser's disk cache.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.get("Content-Type", "").startswith("text/html") and not response.has_header("Cache-Control"):
            add_never_cache_headers(response)
        # Private records: never in a search engine, if the app is ever reachable from the internet.
        response.setdefault("X-Robots-Tag", "noindex, nofollow")
        return response
