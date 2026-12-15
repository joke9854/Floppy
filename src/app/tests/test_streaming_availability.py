from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from api import details_screen
from app.providers import credentials, streaming_availability

KEY = "test-streaming-key"


def _response(options, status=200, country="it"):
    response = Mock(status_code=status, ok=status < 400)
    response.json.return_value = {"streamingOptions": {country: options}}
    return response


def _option(service_id, name, kind, link, **extra):
    return {
        "service": {"id": service_id, "name": name},
        "type": kind,
        "link": link,
        **extra,
    }


OPTIONS = [
    _option(
        "netflix", "Netflix", "subscription", "https://www.netflix.com/title/80174608"
    ),
    _option(
        "prime",
        "Prime Video",
        "addon",
        "https://www.primevideo.com/detail/addon",
        addon={"id": "paramountplusit", "name": "Paramount+"},
    ),
    _option(
        "prime", "Prime Video", "subscription", "https://www.primevideo.com/detail/sub"
    ),
    _option("apple", "Apple TV", "subscription", "https://tv.apple.com/it/movie/sub"),
    _option("apple", "Apple TV", "rent", "https://tv.apple.com/it/movie/rent"),
    _option("now", "Now", "subscription", "javascript:alert(1)"),
]


@override_settings(STREAMING_AVAILABILITY_API_KEY=KEY)
class DirectLinkTests(TestCase):
    """A TMDB provider's tile finds the title's page on its service."""

    def setUp(self):
        cache.clear()

    def _link(self, name, **kwargs):
        return streaming_availability.direct_link(
            "movie", "188927", "IT", name, **kwargs
        )

    @patch("app.providers.streaming_availability.requests.get")
    def test_service_names_match_the_api(self, get):
        get.return_value = _response(OPTIONS)

        self.assertEqual(
            self._link("Netflix"), "https://www.netflix.com/title/80174608"
        )
        self.assertEqual(
            self._link("Netflix basic with Ads"),
            "https://www.netflix.com/title/80174608",
        )
        # Prime Video itself, never its Paramount+ add-on.
        self.assertEqual(
            self._link("Amazon Prime Video"), "https://www.primevideo.com/detail/sub"
        )
        self.assertEqual(
            self._link("Paramount+ Amazon Channel"),
            "https://www.primevideo.com/detail/addon",
        )
        # One lookup per title and country, kept for the other tiles.
        get.assert_called_once()
        self.assertEqual(get.call_args.kwargs["headers"], {"X-API-Key": KEY})
        self.assertEqual(get.call_args.kwargs["params"]["country"], "it")

    @patch("app.providers.streaming_availability.requests.get")
    def test_rent_or_buy_tile_prefers_that_option(self, get):
        get.return_value = _response(OPTIONS)

        self.assertEqual(
            self._link("Apple TV Store", rent_buy=True),
            "https://tv.apple.com/it/movie/rent",
        )
        self.assertEqual(self._link("Apple TV+"), "https://tv.apple.com/it/movie/sub")

    @patch("app.providers.streaming_availability.requests.get")
    def test_unknown_service_or_unsafe_link_has_none(self, get):
        get.return_value = _response(OPTIONS)

        self.assertIsNone(self._link("Timvision"))
        self.assertIsNone(self._link("NOW"))

    @patch("app.providers.streaming_availability.requests.get")
    def test_failure_has_none_and_waits_an_hour(self, get):
        get.return_value = _response([], status=429)

        self.assertIsNone(self._link("Netflix"))
        self.assertIsNone(self._link("Netflix"))
        get.assert_called_once()

    @override_settings(STREAMING_AVAILABILITY_API_KEY="")
    @patch("app.providers.streaming_availability.requests.get")
    def test_without_a_key_asks_nothing(self, get):
        self.assertIsNone(self._link("Netflix"))
        get.assert_not_called()

    @override_settings(STREAMING_AVAILABILITY_API_KEY="")
    @patch("app.providers.streaming_availability.requests.get")
    def test_a_personal_key_is_used_in_its_user_scope(self, get):
        get.return_value = _response(OPTIONS)
        user = get_user_model().objects.create_user(username="keyed", password="x")
        credentials.set_user("streaming_availability", user, {"api_key": "personal"})

        with credentials.current_user_scope(user):
            link = self._link("Netflix")

        self.assertEqual(link, "https://www.netflix.com/title/80174608")
        self.assertEqual(get.call_args.kwargs["headers"], {"X-API-Key": "personal"})

    @patch("app.providers.streaming_availability.requests.get")
    def test_without_network_only_the_cache_answers(self, get):
        self.assertIsNone(
            streaming_availability.offers("movie", "188927", "IT", allow_network=False)
        )
        get.assert_not_called()


@override_settings(STREAMING_AVAILABILITY_API_KEY=KEY)
class WatchLinkViewTests(TestCase):
    """The tile's redirect: the direct link, else the search, else TMDB."""

    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username="watch", password="x")
        self.user.watch_provider_region = "IT"
        self.user.save(update_fields=["watch_provider_region"])
        self.client.force_login(self.user)
        self.url = reverse(
            "watch_link", kwargs={"media_type": "movie", "media_id": 188927}
        )

    @patch("app.providers.streaming_availability.requests.get")
    def test_known_title_opens_on_the_service(self, get):
        get.return_value = _response(OPTIONS)

        response = self.client.get(
            self.url, {"service": "Netflix", "title": "Star Trek Beyond"}
        )

        self.assertRedirects(
            response,
            "https://www.netflix.com/title/80174608",
            fetch_redirect_response=False,
        )

    @patch("app.providers.streaming_availability.requests.get")
    def test_falls_back_to_the_search_then_tmdb(self, get):
        get.return_value = _response([])

        search = self.client.get(
            self.url, {"service": "Disney Plus", "title": "Star Trek"}
        )
        tmdb = self.client.get(self.url, {"service": "Timvision", "title": "Star Trek"})

        self.assertEqual(
            search["Location"], "https://www.disneyplus.com/search?q=Star%20Trek"
        )
        self.assertEqual(
            tmdb["Location"], "https://www.themoviedb.org/movie/188927/watch?locale=IT"
        )

    def test_signed_out_visitor_is_sent_to_sign_in(self):
        self.client.logout()

        response = self.client.get(self.url, {"service": "Netflix"})

        self.assertEqual(response.status_code, 302)
        self.assertNotIn("netflix", response["Location"])


class WatchOnRouteTests(TestCase):
    """With a key, a signed-in user's tiles go through the redirect."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(username="route", password="x")
        self.request = Mock(user=self.user)
        self.media = {"source": "tmdb", "media_type": "movie", "media_id": "188927"}
        self.watch_on = {
            "subscription": [{"provider_name": "Netflix", "offers": ["flatrate"]}],
            "rent_buy": [
                {"provider_name": "Apple TV Store", "offers": ["rent", "buy"]}
            ],
            "link": "https://www.themoviedb.org/movie/188927/watch?locale=IT",
        }

    @override_settings(STREAMING_AVAILABILITY_API_KEY=KEY)
    def test_tiles_use_the_redirect(self):
        route = details_screen._direct_route(self.request, self.media)
        chips = details_screen._watch_on(self.watch_on, "Star Trek Beyond", route)

        self.assertEqual(
            chips["subscription"][0]["url"],
            "/watch-link/tmdb/movie/188927?service=Netflix&title=Star+Trek+Beyond",
        )
        self.assertTrue(chips["rent_buy"][0]["url"].endswith("&offer=buy"))

    @override_settings(STREAMING_AVAILABILITY_API_KEY="")
    def test_without_a_key_tiles_open_the_search(self):
        self.assertIsNone(details_screen._direct_route(self.request, self.media))


MERGE_OPTIONS = [
    _option(
        "netflix",
        "Netflix",
        "subscription",
        "https://www.netflix.com/title/80174608",
        quality="hd",
        expiresSoon=True,
        expiresOn=1799020800,
    ),
    _option(
        "apple",
        "Apple TV",
        "rent",
        "https://tv.apple.com/it/movie/rent",
        quality="uhd",
        price={"formatted": "3.99 EUR"},
    ),
    _option(
        "apple",
        "Apple TV",
        "buy",
        "https://tv.apple.com/it/movie/buy",
        quality="uhd",
        price={"formatted": "9.99 EUR"},
    ),
    _option(
        "rakutentv",
        "Rakuten TV",
        "rent",
        "https://www.rakuten.tv/it/movies/rent",
        price={"formatted": "3.99 EUR"},
    ),
    _option(
        "apple",
        "Apple TV",
        "addon",
        "https://tv.apple.com/it/channel/paramount",
        addon={"id": "tvs.sbd.1000439", "name": "Paramount+"},
    ),
]


@override_settings(STREAMING_AVAILABILITY_API_KEY=KEY)
class WatchOnMergeTests(TestCase):
    """The row merges TMDB's providers with Streaming Availability's."""

    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username="merge", password="x")
        self.request = Mock(user=self.user)
        self.context = {
            "media": {
                "source": "tmdb",
                "media_type": "movie",
                "media_id": "188927",
                "title": "Star Trek Beyond",
            },
            "watch_on_region": "IT",
            "watch_on": {
                "subscription": [
                    {"provider_name": "Netflix", "offers": ["flatrate"]},
                    {"provider_name": "Timvision", "offers": ["flatrate"]},
                ],
                "rent_buy": [
                    {"provider_name": "Apple TV Store", "offers": ["rent", "buy"]}
                ],
                "link": "https://www.themoviedb.org/movie/188927/watch?locale=IT",
            },
        }

    def _row(self, *, allow_network=True):
        return details_screen._watch_on_for(
            self.request, self.context, allow_network=allow_network
        )

    @patch("app.providers.streaming_availability.requests.get")
    def test_tiles_link_to_the_title_and_services_are_added(self, get):
        get.return_value = _response(MERGE_OPTIONS)

        row = self._row()

        netflix, timvision, channel = row["subscription"]
        self.assertEqual(netflix["url"], "https://www.netflix.com/title/80174608")
        self.assertEqual(netflix["quality"], "HD")
        self.assertEqual(netflix["leaving"], "2027-01-04")
        # Only TMDB lists it: its search, else TMDB's page, as without a key.
        self.assertEqual(timvision["url"], self.context["watch_on"]["link"])
        self.assertIsNone(timvision["price"])
        self.assertEqual(channel["name"], "Paramount+ Apple TV Channel")
        self.assertEqual(channel["url"], "https://tv.apple.com/it/channel/paramount")
        apple, rakuten = row["rent_buy"]
        self.assertEqual(apple["url"], "https://tv.apple.com/it/movie/rent")
        self.assertEqual(apple["price"], "Rent 3.99 EUR · Buy 9.99 EUR")
        self.assertEqual(apple["quality"], "4K")
        self.assertEqual(
            (rakuten["name"], rakuten["offer"], rakuten["price"]),
            ("Rakuten TV", "Rent", "Rent 3.99 EUR"),
        )
        self.assertEqual(row["listed_by"], "streaming_availability")

    @patch("app.providers.streaming_availability.requests.get")
    def test_first_paint_reads_the_cache_and_routes_tiles(self, get):
        row = self._row(allow_network=False)

        get.assert_not_called()
        self.assertEqual(row["listed_by"], "tmdb")
        self.assertTrue(row["subscription"][0]["url"].startswith("/watch-link/"))

    @patch("app.providers.streaming_availability.requests.get")
    def test_failed_lookup_keeps_tmdbs_row(self, get):
        get.return_value = _response([], status=429)

        row = self._row()

        self.assertEqual(row["listed_by"], "tmdb")
        self.assertEqual(len(row["subscription"]), 2)
        self.assertTrue(row["subscription"][0]["url"].startswith("/watch-link/"))
