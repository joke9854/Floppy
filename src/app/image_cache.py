"""Safe, instance-wide caching for approved provider artwork URLs."""

import base64
import binascii
import hashlib
import json
import logging
import tempfile
import time
from contextlib import suppress
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlparse

import requests
from django.conf import settings
from django.core.cache import cache
from django.core.signals import request_started
from django.core.signing import BadSignature, Signer
from django.db import connection
from django.http import FileResponse, HttpResponse, HttpResponseNotFound
from django.urls import reverse

from app.models.application_settings import ApplicationSettings

logger = logging.getLogger(__name__)

SETTING_CACHE_KEY = "application_settings:image_caching_enabled"
SETTING_CACHE_SECONDS = 300
# A page renders one image URL per poster, and each asked Redis for the toggle
# (~100 round trips on a season page). The answer is kept in-process for the
# rest of the request (reset when the next one starts) and at most this long,
# which bounds it in Celery workers, where no request starts.
LOCAL_SETTING_SECONDS = 5
_local_setting = {"value": None, "expires": 0.0}


def _forget_local_setting(**_kwargs):
    _local_setting["value"] = None
    _render_versions.clear()


request_started.connect(_forget_local_setting, dispatch_uid="image_cache_setting")
CACHE_MAX_AGE_SECONDS = 86400
DAY_SECONDS = 24 * 60 * 60
RETENTION_CACHE_KEY = "application_settings:image_cache_days"
DEFAULT_RETENTION_DAYS = 30
# The nightly check downloads at most this many expired copies again, so one
# run stays short; the rest are picked up on the following nights.
REVALIDATE_PER_RUN = 500
MAX_IMAGE_BYTES = 10 * 1024 * 1024
REQUEST_TIMEOUT = (5, 15)
MAX_REDIRECTS = 3
HTTP_OK = 200
HTTP_MULTIPLE_CHOICES = 300
HTTP_BAD_REQUEST = 400
HTTP_SERVER_ERROR = 500
BYTES_PER_UNIT = 1024
SIGNER_SALT = "floppy.image-cache"

# Exact host matching is intentional. Wildcards are limited to suffixes whose
# parent domain is itself a provider-owned image CDN.
APPROVED_IMAGE_HOSTS = frozenset(
    {
        "image.tmdb.org",
        "artworks.thetvdb.com",
        "assets.fanart.tv",
        "cdn.myanimelist.net",
        "images.igdb.com",
        "covers.openlibrary.org",
        "assets.hardcover.app",
        "comicvine.gamespot.com",
        "cf.geekdo-images.com",
        "coverartarchive.org",
        "upload.wikimedia.org",
        "static.pocketcasts.com",
        "media.kitsu.app",
        "s4.anilist.co",
    },
)
APPROVED_IMAGE_HOST_SUFFIXES = (".mzstatic.com",)
# These keep their pictures at the Internet Archive and answer with a redirect
# there. Anyone can upload to it, so it is followed from these hosts only and
# is not approved as a picture's own address.
ARCHIVE_BACKED_HOSTS = frozenset({"covers.openlibrary.org", "coverartarchive.org"})
ARCHIVE_HOST = "archive.org"

# Card sizes (v2 P2-C). A cached original wider than a requested width gets a
# resized copy beside it, made on its first request and named after the
# original's content hash, so a page that names that hash in its URL (v=) can
# let browsers keep the image without asking again. TMDB images are sized by
# TMDB itself (tmdb_size), so these serve the other providers: fanart.tv,
# TVDB, IGDB, MAL and the rest. Only these widths (every width a template
# asks for; a test keeps them in step) are made; any other w is ignored and
# the original is sent.
VARIANT_WIDTHS = frozenset({92, 154, 185, 300, 342, 500, 780, 1280})
VARIANT_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
# Part of every version: change it when the resize settings change, so the
# copies made with the old ones are neither served nor kept.
VARIANT_RECIPE = "1"
VARIANT_SUFFIX = ".img"
VARIANT_JPEG_QUALITY = 85
IMMUTABLE_MAX_AGE_SECONDS = 365 * DAY_SECONDS
# Rendered versions for the current request (cleared when the next starts): a
# card asks for its poster at two or three widths.
_render_versions = {}
_UNKNOWN = object()
RENDER_VERSIONS_MAX = 2048
# Checking and signing an address gives the same answer every time, and a page
# of cards does both for each size of each poster: the latest are remembered.
URLS_REMEMBERED = 4096
# A picture the provider says it does not have is not asked for again for this
# long. Discover asked for the same missing posters on every visit, each one a
# download that other pictures waited for.
MISSING_IMAGE_SECONDS = 6 * 60 * 60
# Answers that may be different a moment later: these are asked again.
RETRY_STATUSES = frozenset({408, 425, 429})


def cache_root():
    """Return the persistent derived-data directory for cached images."""
    return Path(settings.FLOPPY_DATA_DIR) / "image-cache"


def _remember_locally(enabled):
    _local_setting["value"] = enabled
    _local_setting["expires"] = time.monotonic() + LOCAL_SETTING_SECONDS
    return enabled


def _setting_value():
    """Read the toggle, creating the singleton lazily for old installs."""
    if _local_setting["value"] is not None and time.monotonic() < _local_setting[
        "expires"
    ]:
        return _local_setting["value"]

    enabled = cache.get(SETTING_CACHE_KEY)
    if isinstance(enabled, bool):
        return _remember_locally(enabled)

    setting, _ = ApplicationSettings.objects.get_or_create(pk=1)
    enabled = bool(setting.image_caching_enabled)
    cache.set(SETTING_CACHE_KEY, enabled, SETTING_CACHE_SECONDS)
    return _remember_locally(enabled)


def is_enabled():
    """Return whether new image proxy URLs should be generated."""
    return _setting_value()


def set_enabled(enabled):
    """Persist the instance-wide toggle and invalidate the shared setting cache."""
    setting, _ = ApplicationSettings.objects.get_or_create(pk=1)
    setting.image_caching_enabled = bool(enabled)
    setting.save(update_fields=["image_caching_enabled"])
    cache.set(SETTING_CACHE_KEY, bool(enabled), SETTING_CACHE_SECONDS)
    _forget_local_setting()
    return bool(enabled)


def invalidate_setting_cache():
    """Invalidate the cached toggle after external/database changes."""
    cache.delete(SETTING_CACHE_KEY)
    cache.delete(RETENTION_CACHE_KEY)
    _forget_local_setting()


def retention_days():
    """Return how many days a cached image is kept before it is checked again."""
    days = cache.get(RETENTION_CACHE_KEY)
    if isinstance(days, int):
        return days
    setting, _ = ApplicationSettings.objects.get_or_create(pk=1)
    days = setting.image_cache_days or DEFAULT_RETENTION_DAYS
    cache.set(RETENTION_CACHE_KEY, days, SETTING_CACHE_SECONDS)
    return days


def set_retention_days(days):
    """Persist the retention (7, 15 or 30 days) and refresh its cached value."""
    allowed = {value for value, _ in ApplicationSettings._meta.get_field("image_cache_days").choices}
    if days not in allowed:
        raise ValueError(days)
    setting, _ = ApplicationSettings.objects.get_or_create(pk=1)
    setting.image_cache_days = days
    setting.save(update_fields=["image_cache_days"])
    cache.set(RETENTION_CACHE_KEY, days, SETTING_CACHE_SECONDS)
    return days


def _is_private_or_local_hostname(hostname):
    """Reject IP literals and names commonly used for local/private services."""
    if not hostname:
        return True
    lowered = hostname.lower().rstrip(".")
    if lowered in {"localhost", "localhost.localdomain"} or lowered.endswith(
        (".localhost", ".local", ".internal", ".lan"),
    ):
        return True
    try:
        address = ip_address(lowered)
    except ValueError:
        return False
    return bool(
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_unspecified
        or address.is_multicast
    )


def _public_hostname(url):
    """Return a plain http(s) URL's public hostname, or None if it is unsafe."""
    if not isinstance(url, str) or not url:
        return None
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    if parsed.scheme.lower() not in {"http", "https"}:
        return None
    try:
        has_credentials_or_port = (
            parsed.username or parsed.password or parsed.port
        )
    except ValueError:
        return None
    if has_credentials_or_port:
        return None
    hostname = parsed.hostname
    if _is_private_or_local_hostname(hostname):
        return None
    return hostname.lower().rstrip(".")


def is_approved_url(url):
    """Return whether a URL is safe to proxy as provider artwork."""
    return isinstance(url, str) and _is_approved(url)


@lru_cache(maxsize=URLS_REMEMBERED)
def _is_approved(url):
    hostname = _public_hostname(url)
    return hostname is not None and (
        hostname in APPROVED_IMAGE_HOSTS
        or any(hostname.endswith(suffix) for suffix in APPROVED_IMAGE_HOST_SUFFIXES)
    )


def _may_follow(source_url, url):
    """Return whether a redirect of source_url's picture may be followed to url."""
    if is_approved_url(url):
        return True
    hostname = _public_hostname(url)
    return (
        hostname is not None
        and _public_hostname(source_url) in ARCHIVE_BACKED_HOSTS
        and (hostname == ARCHIVE_HOST or hostname.endswith(f".{ARCHIVE_HOST}"))
    )


@lru_cache(maxsize=URLS_REMEMBERED)
def _token_for_url(url):
    payload = base64.urlsafe_b64encode(url.encode("utf-8")).decode("ascii")
    return Signer(salt=SIGNER_SALT).sign(payload)


def _url_for_token(token):
    try:
        payload = Signer(salt=SIGNER_SALT).unsign(token)
        return base64.urlsafe_b64decode(payload.encode("ascii")).decode("utf-8")
    except (BadSignature, binascii.Error, ValueError, UnicodeDecodeError):
        return None


def _cache_key(url):
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def _missing_key(url):
    return f"image_cache_missing_{_cache_key(url)}"


def _paths(url):
    key = _cache_key(url)
    root = cache_root()
    return root / f"{key}.data", root / f"{key}.json"


def _version(metadata):
    """Return the version a cached original's copies are named after."""
    content_hash = str((metadata or {}).get("etag") or "").strip('"')
    if len(content_hash) < 16:  # noqa: PLR2004 - a sha256 hex prefix
        return None
    return f"{content_hash[:16]}-{VARIANT_RECIPE}"


def _variant_path(data_path, version, width):
    return data_path.with_name(f"{data_path.stem}.{version}.w{width}{VARIANT_SUFFIX}")


def _render_version(url):
    """Return the cached original's version for a page URL, or None.

    Pages that carry the version are kept by browsers without asking again, so
    no request marks the poster as used any more: rendering it does instead,
    at most once a day, or the retention cleanup would drop posters in use.
    """
    # One read: another request starting may clear the dict meanwhile.
    version = _render_versions.get(url, _UNKNOWN)
    if version is not _UNKNOWN:
        return version
    data_path, metadata_path = _paths(url)
    version = None
    try:
        modified = metadata_path.stat().st_mtime
    except OSError:
        modified = None
    if modified is not None:
        version = _version(_metadata(data_path, metadata_path))
        if version and time.time() - modified > DAY_SECONDS:
            _mark_used(metadata_path)
    if len(_render_versions) >= RENDER_VERSIONS_MAX:
        _render_versions.clear()
    _render_versions[url] = version
    return version


def rewrite_image_url(url, request=None, width=None):
    """Rewrite an approved image URL to Floppy when caching is enabled.

    ``width`` (one of VARIANT_WIDTHS) asks for a card-size copy; once the
    original is cached the URL also names its version.
    """
    if not is_enabled() or not is_approved_url(url):
        return url
    path = reverse("image_cache", kwargs={"token": _token_for_url(url)})
    if width in VARIANT_WIDTHS:
        query = {"w": width}
        version = _render_version(url)
        if version:
            query["v"] = version
        path = f"{path}?{urlencode(query)}"
    if request is not None:
        return request.build_absolute_uri(path)
    return path


def rewrite_payload_images(payload, request=None):
    """Recursively rewrite image-like response fields without changing shape."""
    image_keys = {"image", "image_url", "poster", "backdrop", "logo", "artwork"}
    if isinstance(payload, list):
        return [rewrite_payload_images(value, request=request) for value in payload]
    if isinstance(payload, tuple):
        return tuple(rewrite_payload_images(value, request=request) for value in payload)
    if isinstance(payload, dict):
        return {
            key: (
                rewrite_image_url(value, request=request)
                if key in image_keys and isinstance(value, str)
                else rewrite_payload_images(value, request=request)
            )
            for key, value in payload.items()
        }
    return payload


def _remove_temp(path):
    with suppress(FileNotFoundError):
        Path(path).unlink()


def _fetch_to_disk(url):
    """Fetch one approved URL and atomically publish validated image files."""
    if not is_approved_url(url):
        return False
    current_url = url
    response = None
    temporary_data = None
    try:
        for _ in range(MAX_REDIRECTS + 1):
            if not _may_follow(url, current_url):
                return False
            response = requests.get(
                current_url,
                headers={"Accept": "image/*"},
                timeout=REQUEST_TIMEOUT,
                stream=True,
                allow_redirects=False,
            )
            if response.is_redirect or response.is_permanent_redirect:
                location = response.headers.get("Location")
                response.close()
                response = None
                if not location:
                    return False
                current_url = urljoin(current_url, location)
                continue
            break
        else:
            return False

        if response is None or not HTTP_OK <= response.status_code < HTTP_MULTIPLE_CHOICES:
            if (
                response is not None
                and HTTP_BAD_REQUEST <= response.status_code < HTTP_SERVER_ERROR
                and response.status_code not in RETRY_STATUSES
            ):
                cache.set(_missing_key(url), value=True, timeout=MISSING_IMAGE_SECONDS)
            return False
        content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if not content_type.startswith("image/") or content_type == "image/svg+xml":
            return False
        try:
            content_length = int(response.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = 0
        if content_length > MAX_IMAGE_BYTES:
            return False

        root = cache_root()
        root.mkdir(parents=True, exist_ok=True)
        data_path, metadata_path = _paths(url)
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=root,
            prefix=f".{data_path.stem}.",
            suffix=".tmp",
            delete=False,
        ) as data_file:
            temporary_data = data_file.name
            total = 0
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_IMAGE_BYTES:
                    return False
                data_file.write(chunk)

        # Imported here, not at module scope: Pillow is a C extension that
        # every process importing this module would otherwise carry resident,
        # while only this download path ever decodes an image.
        from PIL import Image, UnidentifiedImageError

        try:
            with Image.open(temporary_data) as image:
                image.verify()
        except (OSError, UnidentifiedImageError):
            return False
        _shrink_fanart(temporary_data, current_url)

        content_hash = hashlib.sha256(Path(temporary_data).read_bytes()).hexdigest()
        # url and fetched_at let the nightly check download it again (revalidate_images).
        metadata = {
            "content_type": content_type,
            "etag": f'"{content_hash}"',
            "url": url,
            "fetched_at": time.time(),
        }
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=root,
            prefix=f".{metadata_path.stem}.",
            suffix=".tmp",
            delete=False,
        ) as metadata_file:
            temporary_metadata = metadata_file.name
            json.dump(metadata, metadata_file, separators=(",", ":"))

        Path(temporary_data).replace(data_path)
        Path(temporary_metadata).replace(metadata_path)
        temporary_data = None
    except (OSError, requests.RequestException, ValueError):
        logger.debug("Unable to cache provider image %s", url, exc_info=True)
        return False
    else:
        return True
    finally:
        if response is not None:
            response.close()
        if temporary_data:
            _remove_temp(temporary_data)
        if "temporary_metadata" in locals():
            _remove_temp(temporary_metadata)


# fanart.tv serves only full-size art (posters ~1000px wide, backgrounds
# 1920px), so the cached copy is shrunk once to what a page draws: card and
# hero posters, and full-width backdrops. Its URLs (/fanart/<name>.jpg) do not
# say which art type they are, so the shape does: a portrait image is a poster,
# a landscape JPEG a background. Logos are transparent PNGs and already small.
FANART_POSTER_WIDTH = 500
FANART_BACKGROUND_WIDTH = 1280


def _shrink_fanart(path, url):
    """Downsize a fanart.tv poster or background in place, keeping its format."""
    if urlparse(url).hostname != "assets.fanart.tv":
        return
    from PIL import Image

    with Image.open(path) as image:
        width, height = image.size
        image_format = image.format
        if height > width:
            max_width = FANART_POSTER_WIDTH
        elif image_format == "JPEG":
            max_width = FANART_BACKGROUND_WIDTH
        else:
            return
        if width <= max_width:
            return
        resized = image.convert("RGB") if image_format == "JPEG" else image.copy()
        resized.thumbnail((max_width, round(height * max_width / width)))
    resized.save(path, format=image_format, quality=85, optimize=True)


def _ensure_variant(data_path, version, width):
    """Return the copy of a cached original at ``width``.

    None means the original is the answer: it is not wider, or not a format
    that is resized (GIF, animations). Raises OSError when resizing fails.
    """
    path = _variant_path(data_path, version, width)
    if path.is_file():
        return path
    from PIL import Image

    temporary = None
    try:
        with Image.open(data_path) as image:
            image_format = image.format
            original_width, original_height = image.size
            if (
                image_format not in VARIANT_FORMATS
                or original_width <= width
                or getattr(image, "is_animated", False)
            ):
                return None
            height = max(1, round(original_height * width / original_width))
            if image_format == "JPEG":
                # Decode at the nearest smaller scale JPEG allows: a fraction
                # of the work and memory of a full decode.
                image.draft("RGB", (width, height))
                resized = image.convert("RGB")
            elif image.mode in {"P", "1"}:
                resized = image.convert("RGBA")
            else:
                resized = image.copy()
        resized.thumbnail((width, height), Image.Resampling.LANCZOS)
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=data_path.parent,
            prefix=f".{path.stem}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = handle.name
            resized.save(
                handle,
                format=image_format,
                quality=VARIANT_JPEG_QUALITY,
                optimize=True,
            )
        Path(temporary).replace(path)
        temporary = None
    except Image.DecompressionBombError as error:
        raise OSError(str(error)) from error
    finally:
        if temporary:
            _remove_temp(temporary)
    return path


def _requested_width(request):
    try:
        width = int(request.GET.get("w", ""))
    except ValueError:
        return None
    return width if width in VARIANT_WIDTHS else None


def _remove_stale_variants(root):
    """Remove copies whose original is gone or has changed; return bytes freed."""
    removed_bytes = 0
    versions = {}
    try:
        paths = list(root.glob(f"*{VARIANT_SUFFIX}"))
    except OSError:
        return 0
    for path in paths:
        key, _, rest = path.name.partition(".")
        if key not in versions:
            data_path, metadata_path = root / f"{key}.data", root / f"{key}.json"
            versions[key] = (
                _version(_metadata(data_path, metadata_path)) if data_path.is_file() else None
            )
        if rest.split(".", 1)[0] == versions[key]:
            continue
        try:
            size = path.stat().st_size
            path.unlink()
        except OSError:
            continue
        removed_bytes += size
    return removed_bytes


def _metadata(data_path, metadata_path):
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(metadata, dict):
        return None
    return metadata


def _mark_used(metadata_path):
    # Only the metadata file records use. nginx builds the poster's ETag and
    # Last-Modified from the data file's mtime, so touching that file made
    # every view a new version and revalidations never got a 304.
    with suppress(OSError):
        metadata_path.touch()


def _last_used(data_path, metadata_path):
    times = []
    for path in (data_path, metadata_path):
        try:
            times.append(path.stat().st_mtime)
        except OSError:
            continue
    return max(times) if times else 0


def serve_cached_image(token, request):
    """Return a cached image, fetching it only when the feature is enabled."""
    url = _url_for_token(token)
    if not url or not is_approved_url(url):
        return HttpResponseNotFound()
    data_path, metadata_path = _paths(url)
    metadata = _metadata(data_path, metadata_path)
    if not data_path.is_file() or metadata is None:
        if not is_enabled() or cache.get(_missing_key(url)):
            return HttpResponseNotFound()
        # The toggle may have been read from the database: give the connection
        # back, or slow downloads would hold the pages' share of the pool.
        if not connection.in_atomic_block:
            connection.close()
        if not _fetch_to_disk(url):
            return HttpResponseNotFound()
        metadata = _metadata(data_path, metadata_path)
        if metadata is None:
            return HttpResponseNotFound()

    _mark_used(metadata_path)
    etag = metadata.get("etag")
    version = _version(metadata)
    # The answer is fixed by the version unless resizing failed and the
    # original stands in for the copy this once.
    settled = version is not None
    width = _requested_width(request)
    if width is not None and version is not None:
        try:
            variant = _ensure_variant(data_path, version, width)
        except OSError:
            logger.debug("Unable to resize cached image to %s", width, exc_info=True)
            variant = None
            settled = False
        if variant is not None:
            data_path = variant
            etag = f'"{version}-w{width}"'
    if etag and request.headers.get("If-None-Match") == etag:
        response = HttpResponse(status=304)
    elif settings.IMAGE_CACHE_ACCEL_REDIRECT:
        # Behind the container's nginx: it sends the file, so a page of posters
        # no longer queues behind the few gunicorn threads. nginx keeps this
        # Content-Type and Cache-Control and answers If-None-Match itself.
        response = HttpResponse(
            content_type=metadata.get("content_type", "application/octet-stream"),
        )
        response["X-Accel-Redirect"] = f"{settings.IMAGE_CACHE_ACCEL_REDIRECT}{data_path.name}"
    else:
        response = FileResponse(
            data_path.open("rb"),
            content_type=metadata.get("content_type", "application/octet-stream"),
        )
        response["Content-Length"] = str(data_path.stat().st_size)
    if etag:
        response["ETag"] = etag
    if settled and request.GET.get("v") == version:
        response["Cache-Control"] = f"public, max-age={IMMUTABLE_MAX_AGE_SECONDS}, immutable"
    else:
        response["Cache-Control"] = f"public, max-age={CACHE_MAX_AGE_SECONDS}"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def cache_stats():
    """Return the number of cached images and total bytes on disk."""
    root = cache_root()
    count = 0
    total_bytes = 0
    try:
        for path in root.iterdir():
            if path.is_file() and path.suffix in {".data", ".json", VARIANT_SUFFIX}:
                total_bytes += path.stat().st_size
                if path.suffix == ".data":
                    count += 1
    except OSError:
        pass
    return {"count": count, "bytes": total_bytes}


def clear_cache():
    """Delete all published cached images and metadata."""
    root = cache_root()
    removed_count = 0
    removed_bytes = 0
    try:
        paths = [
            path
            for path in root.iterdir()
            if path.is_file() and path.suffix in {".data", ".json", VARIANT_SUFFIX}
        ]
    except OSError:
        return {"removed_count": 0, "removed_bytes": 0}
    for path in paths:
        try:
            size = path.stat().st_size
            path.unlink()
        except OSError:
            continue
        removed_bytes += size
        if path.suffix == ".data":
            removed_count += 1
    return {"removed_count": removed_count, "removed_bytes": removed_bytes}


def cleanup_stale_images():
    """Remove image entries not accessed within the retention (retention_days)."""
    root = cache_root()
    cutoff = time.time() - retention_days() * DAY_SECONDS
    removed_count = 0
    removed_bytes = 0
    try:
        data_paths = list(root.glob("*.data"))
    except OSError:
        return {"removed_count": 0, "removed_bytes": 0}
    for data_path in data_paths:
        try:
            metadata_path = data_path.with_suffix(".json")
            if _last_used(data_path, metadata_path) > cutoff:
                continue
            paths = [data_path, metadata_path]
            entry_bytes = 0
            for path in paths:
                try:
                    entry_bytes += path.stat().st_size
                    path.unlink()
                except FileNotFoundError:
                    continue
            removed_count += 1
            removed_bytes += entry_bytes
        except OSError:
            continue
    removed_bytes += _remove_stale_variants(root)
    return {"removed_count": removed_count, "removed_bytes": removed_bytes}


def revalidate_images(limit=REVALIDATE_PER_RUN):
    """Download copies older than the retention again, to pick up changed art.

    A refetch replaces the copy atomically; a failed one leaves it in place to
    be tried again next night. Entries cached before the source URL was
    recorded cannot be refetched here, so they are dropped and come back on
    their next view.
    """
    summary = {"refreshed": 0, "dropped": 0, "failed": 0}
    if not is_enabled():
        return summary
    cutoff = time.time() - retention_days() * DAY_SECONDS
    try:
        metadata_paths = list(cache_root().glob("*.json"))
    except OSError:
        return summary
    for metadata_path in metadata_paths:
        if summary["refreshed"] + summary["failed"] >= limit:
            break
        data_path = metadata_path.with_suffix(".data")
        metadata = _metadata(data_path, metadata_path)
        if metadata is None:
            continue
        url = metadata.get("url")
        if not url:
            for path in (data_path, metadata_path):
                with suppress(OSError):
                    path.unlink()
            summary["dropped"] += 1
            continue
        if (metadata.get("fetched_at") or 0) > cutoff:
            continue
        summary["refreshed" if _fetch_to_disk(url) else "failed"] += 1
    return summary


def format_bytes(value):
    """Format a disk byte count for the settings page."""
    value = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < BYTES_PER_UNIT or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= BYTES_PER_UNIT
    return "0 B"
