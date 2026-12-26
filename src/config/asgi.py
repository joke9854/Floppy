"""ASGI entry point for the Floppy web process (v2 P2-B).

gunicorn runs this with ``config.asgi_worker.FloppyUvicornWorker``.
``config/wsgi.py`` stays for ``runserver``, source installs and the bench
script.

Django runs each sync view in a thread of its own under ASGI, so nothing
caps how many run at once the way gthread's ``GUNICORN_THREADS`` did. The
cap is kept here: at most that many requests per worker are inside Django
at a time (posters are counted apart) and the rest wait, as they waited for
a free thread before. The Postgres pool is sized from the same number
(``DB_POOL_MAX``), so pages can't run it out; posters hold no connection
while they download.
"""

import asyncio
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_application = get_asgi_application()

# A poster Floppy has not saved yet is downloaded inside its request, for up to
# 20 seconds, and a page asks for dozens at once. In the pages' own slots they
# kept every other page waiting (10 s for Home behind 40 new posters), so they
# have as many slots of their own. They read files; the one database read they
# may do gives its connection back before the download (image_cache).
IMAGE_PATH_PREFIX = "/image-cache/"

# Long-lived streams hold their slot for hours; they release the database
# before streaming and must not block ordinary requests.
UNCAPPED_PATH_PREFIXES = ("/api/v1/events",)


class ConcurrencyLimit:
    """Let at most `limit` HTTP requests, and as many posters, in at once."""

    def __init__(self, app, limit, uncapped_prefixes=UNCAPPED_PATH_PREFIXES):
        """Wrap `app`; the semaphores are made later, in the worker's loop."""
        self.app = app
        self.limit = max(1, int(limit))
        self.uncapped_prefixes = uncapped_prefixes
        self._semaphores = {}

    async def __call__(self, scope, receive, send):
        """Pass the request on once a slot is free."""
        path = scope.get("path", "")
        if scope["type"] != "http" or path.startswith(self.uncapped_prefixes):
            await self.app(scope, receive, send)
            return
        lane = path.startswith(IMAGE_PATH_PREFIX)
        # Created on first use, inside the worker's event loop.
        if lane not in self._semaphores:
            self._semaphores[lane] = asyncio.Semaphore(self.limit)
        async with self._semaphores[lane]:
            await self.app(scope, receive, send)


def _request_limit():
    from config.runtime_profile import gunicorn_threads

    return gunicorn_threads()


application = ConcurrencyLimit(django_application, _request_limit())
