"""The detail page screen for the new web app (v2 P4-C1).

Three reads of the Django movie and show page, built by the page's own
builders (see `api.details_screen`): the hero (the shell phase, caches only),
the sections below it (the secondary phase) and one season's episodes (what
a season pill or "Show more" loads). Other media types answer 400, and the
web keeps their Django page.
"""

import logging
from http import HTTPStatus as HTTP  # noqa: N814

from django.contrib.auth import get_user_model
from django.db.models.functions import Lower
from django.http import HttpResponse
from drf_spectacular.utils import (
    OpenApiParameter,
    PolymorphicProxySerializer,
    extend_schema,
)
from rest_framework import serializers
from rest_framework import views as drf_views
from rest_framework.response import Response

from app.models import MediaTypes
from app.providers import credentials

from .authentication import SessionOrSignedOut, admit_signed_out
from .calendar_screen import CalendarScreenSerializer, build_calendar_screen
from .collection_screen import CollectionScreenSerializer, build_collection_screen
from .contract_serializers import DetailErrorSerializer
from .create_screen import (
    PARENT_KINDS,
    CreateParentsSerializer,
    CreateScreenSerializer,
    build_create_parents,
    build_create_screen,
)
from .details_media_screen import (
    PODCAST_SOURCES,
    AlbumScreenSerializer,
    ArtistScreenSerializer,
    PodcastEpisodesPageSerializer,
    PodcastScreenSerializer,
    build_album_screen,
    build_artist_screen,
    build_podcast_screen,
    build_podcast_show_screen_by_id,
)
from .details_screen import (
    DETAIL_SCREEN_TYPES,
    DetailGraphsSerializer,
    DetailPeopleSerializer,
    DetailSeasonSerializer,
    DetailSectionsSerializer,
    DetailShellSerializer,
    DetailTrailersSerializer,
    build_detail_screen,
)
from .discover_screen import (
    DiscoverRowPageSerializer,
    DiscoverScreenSerializer,
    build_discover_row,
    build_discover_screen,
)
from .episode_ordering_screen import (
    EpisodeOrderingScreenSerializer,
    build_episode_ordering_screen,
)
from .episode_screen import EpisodeScreenSerializer, build_episode_screen
from .history_screen import HistoryScreenSerializer, build_history_screen
from .issue_screen import IssueScreenSerializer, build_issue_screen
from .list_add_screen import MODES as LIST_SEARCH_MODES
from .list_add_screen import (
    ListPreviewSerializer,
    ListSearchSerializer,
    build_list_preview,
    build_list_search,
    list_for_mode,
)
from .list_detail_screen import ListPageSerializer, build_list_detail_screen
from .lists_screen import ListsScreenSerializer, build_lists_screen
from .person_screen import PersonScreenSerializer, build_person_screen
from .profile_screen import ProfileScreenSerializer, build_profile_screen
from .recap_screen import RecapScreenSerializer, build_recap_screen
from .search_screen import (
    SearchPaletteSerializer,
    SearchScreenSerializer,
    build_search_palette,
    build_search_screen,
)
from .sessions_screen import SessionsScreenSerializer, build_sessions_screen
from .settings_screen import SettingsScreenSerializer, build_settings_screen
from .statistics_screen import StatisticsScreenSerializer, build_statistics_screen
from .statistics_talent_screen import StatisticsTalentSerializer, build_talent_screen
from .studio_screen import StudioScreenSerializer, build_studio_screen
from .tags_screen import TagsScreenSerializer, build_tags_screen
from .track_screen import (
    ACTIVITY_ONLY_TYPES,
    TRACK_SCREEN_TYPES,
    TRACKER_SCREEN_TYPES,
    ActivityScreenSerializer,
    TrackCollectionSerializer,
    TrackScreenSerializer,
    build_activity_screen,
    build_track_screen,
    build_tracker_screen,
    collection_form,
    tracker_context,
)

logger = logging.getLogger(__name__)

_NOTE = (
    " Built by the Django page's own builder, so it shows what the page shows. "
    "Like the page, the read can store metadata it resolves, so integration "
    "tokens cannot call it."
)
_UNSUPPORTED = {"detail": "This media type has no web detail page yet."}
_REDIRECTED = {"detail": "The Django page answers this title with a redirect."}


class _TitlePageRead(drf_views.APIView):
    """A read of a title's page, which Django also shows signed out (P4-P8).

    A signed-out visitor, or ``?public_view=1`` (with ``public_list=<ref>``
    from a public list's card), gets the page's public view: no tracking and
    no actions; the payload says ``public``. Tokens stay refused.
    """

    permission_classes = [SessionOrSignedOut]


def _screen(request, media_type, source, media_id, part, serializer):
    if media_type not in DETAIL_SCREEN_TYPES:
        return Response(_UNSUPPORTED, status=HTTP.BAD_REQUEST)
    admit_signed_out(request)
    with credentials.current_user_scope(request.user):
        data = build_detail_screen(request._request, media_type, source, media_id, part)
    if isinstance(data, HttpResponse):
        return Response(_REDIRECTED, status=HTTP.BAD_REQUEST)
    if data is None:
        return Response(
            {"detail": "This show has no such season."}, status=HTTP.NOT_FOUND
        )
    return Response(serializer(data).data, status=HTTP.OK)


# /api/v1/details/{media_type}/{source}/{media_id}/
class DetailShellView(_TitlePageRead):
    """The hero of a movie or show page: what the page paints first."""

    @extend_schema(
        operation_id="getDetailShell",
        description="The hero, read from caches only, so it never waits on a provider."
        + _NOTE,
        responses={200: DetailShellSerializer, 400: DetailErrorSerializer},
    )
    def get(self, request, media_type, source, media_id):
        """Return the hero of the page."""
        return _screen(
            request, media_type, source, media_id, "shell", DetailShellSerializer
        )


# /api/v1/details/{media_type}/{source}/{media_id}/sections/
class DetailSectionsView(_TitlePageRead):
    """The sections below the hero of a movie or show page."""

    @extend_schema(
        operation_id="getDetailSections",
        description=(
            "Episodes (a show's season on screen), Your Plays, related lists, cast, "
            "More Like This and Information, with a backdrop and Watch on the "
            "hero lacked. It may fetch from the provider." + _NOTE
        ),
        parameters=[
            OpenApiParameter(
                "season",
                int,
                description="The season on screen; else the next episode's, else the first.",
            ),
            OpenApiParameter(
                "episode_page",
                int,
                description="A comic volume's page of issues (`issues_more.page`).",
            ),
        ],
        responses={200: DetailSectionsSerializer, 400: DetailErrorSerializer},
    )
    def get(self, request, media_type, source, media_id):
        """Return the sections of the page."""
        return _screen(
            request, media_type, source, media_id, "secondary", DetailSectionsSerializer
        )


# /api/v1/details/tv/{source}/{media_id}/season/?season=N
class DetailSeasonView(_TitlePageRead):
    """One season of a show page's episode list."""

    @extend_schema(
        operation_id="getDetailSeason",
        description="One season's episodes, as a season pill or Show more loads them."
        + _NOTE,
        parameters=[
            OpenApiParameter("season", int, required=True),
            OpenApiParameter(
                "episode_page", int, description="From `load_more.querystring`."
            ),
        ],
        responses={
            200: DetailSeasonSerializer,
            400: DetailErrorSerializer,
            404: DetailErrorSerializer,
        },
    )
    def get(self, request, source, media_id):
        """Return one season's episodes."""
        if not request.GET.get("season", "").isdigit():
            return Response({"detail": "season is required."}, status=HTTP.BAD_REQUEST)
        return _screen(
            request, "tv", source, media_id, "season", DetailSeasonSerializer
        )


# /api/v1/details/anime/{source}/{media_id}/season/?season=N
class DetailAnimeSeasonView(_TitlePageRead):
    """One season of an anime page's episode list (the anime bucket's rows)."""

    @extend_schema(
        operation_id="getDetailAnimeSeason",
        description="One season's episodes of an anime filed as a series: the rows "
        "read the anime bucket, and the links open the anime episode pages." + _NOTE,
        parameters=[
            OpenApiParameter("season", int, required=True),
            OpenApiParameter(
                "episode_page", int, description="From `load_more.querystring`."
            ),
        ],
        responses={
            200: DetailSeasonSerializer,
            400: DetailErrorSerializer,
            404: DetailErrorSerializer,
        },
    )
    def get(self, request, source, media_id):
        """Return one season's episodes."""
        if not request.GET.get("season", "").isdigit():
            return Response({"detail": "season is required."}, status=HTTP.BAD_REQUEST)
        return _screen(
            request, "anime", source, media_id, "season", DetailSeasonSerializer
        )


# /api/v1/details/{media_type}/{source}/{media_id}/trailers/
class DetailTrailersView(_TitlePageRead):
    """A movie's or show's trailers and teasers (the page's ?fragment=trailers)."""

    @extend_schema(
        operation_id="getDetailTrailers",
        description=(
            "Every trailer and teaser, a show's own first, then its newest seasons'. "
            "TMDB titles only; an empty list otherwise or while TMDB is unreachable."
            + _NOTE
        ),
        responses={200: DetailTrailersSerializer, 400: DetailErrorSerializer},
    )
    def get(self, request, media_type, source, media_id):
        """Return the trailers."""
        return _screen(
            request, media_type, source, media_id, "trailers", DetailTrailersSerializer
        )


# /api/v1/details/{media_type}/{source}/{media_id}/people/
class DetailPeopleView(_TitlePageRead):
    """A movie's or show's full cast and crew (the rows show the first 20)."""

    @extend_schema(
        operation_id="getDetailPeople",
        description=(
            "Everyone in the cast and crew, for the page's See All panel; "
            "`people_more` on the sections says when it has more than the rows. "
            "Characters carry TVDB's picture where there is one." + _NOTE
        ),
        responses={200: DetailPeopleSerializer, 400: DetailErrorSerializer},
    )
    def get(self, request, media_type, source, media_id):
        """Return the full cast and crew."""
        return _screen(
            request, media_type, source, media_id, "people", DetailPeopleSerializer
        )


# /api/v1/details/{tv|anime}/{source}/{media_id}/graphs/
class DetailGraphsView(_TitlePageRead):
    """A show's ratings graphs (the score chips' series graphs)."""

    @extend_schema(
        operation_id="getDetailGraphs",
        description=(
            "The provider, Trakt and IMDb ratings heatmaps (rows are episodes, "
            "columns seasons); null for a kind with nothing stored. Trakt is not "
            "polled: this returns what is stored. 400 for a type without graphs."
            + _NOTE
        ),
        responses={200: DetailGraphsSerializer, 400: DetailErrorSerializer},
    )
    def get(self, request, media_type, source, media_id):
        """Return the ratings graphs."""
        if media_type not in ("tv", "anime"):
            return Response(_UNSUPPORTED, status=HTTP.BAD_REQUEST)
        return _screen(
            request, media_type, source, media_id, "graphs", DetailGraphsSerializer
        )


def _media_screen(request, builder, serializer, *args):
    """Run a music or podcast page builder: 400 for the page's redirect, 404 for none."""
    with credentials.current_user_scope(request.user):
        data = builder(request._request, *args)
    if isinstance(data, HttpResponse):
        return Response(_REDIRECTED, status=HTTP.BAD_REQUEST)
    if data is None:
        return Response({"detail": "Not found."}, status=HTTP.NOT_FOUND)
    return Response(serializer(data).data, status=HTTP.OK)


# /api/v1/details/music/artist/{artist_id}/
class MusicArtistScreenView(drf_views.APIView):
    """A music artist page for the new web app (v2 P4-L2)."""

    @extend_schema(
        operation_id="getMusicArtistScreen",
        description=(
            "The artist page: bio, details, members, the discography with your play "
            "counts and scores, built by the Django page's own builder. 400 when "
            "the page answers with a redirect (a merged artist); the web opens the "
            "Django page." + _NOTE
        ),
        responses={
            200: ArtistScreenSerializer,
            400: DetailErrorSerializer,
            404: DetailErrorSerializer,
        },
    )
    def get(self, request, artist_id):
        """Return the artist page."""
        return _media_screen(
            request, build_artist_screen, ArtistScreenSerializer, int(artist_id)
        )


# /api/v1/details/music/artist/{artist_id}/album/{album_id}/
class MusicAlbumScreenView(drf_views.APIView):
    """A music album page for the new web app (v2 P4-L2)."""

    @extend_schema(
        operation_id="getMusicAlbumScreen",
        description=(
            "The album page: details, genres and every track with the exact "
            "instants of your plays (newest first), built by the Django page's own "
            "builder. 400 when the page answers with a redirect (an album that "
            "canonicalizes elsewhere, or another artist's URL)." + _NOTE
        ),
        responses={
            200: AlbumScreenSerializer,
            400: DetailErrorSerializer,
            404: DetailErrorSerializer,
        },
    )
    def get(self, request, artist_id, album_id):
        """Return the album page."""
        return _media_screen(
            request,
            build_album_screen,
            AlbumScreenSerializer,
            int(artist_id),
            int(album_id),
        )


# /api/v1/details/podcast/{source}/{podcast_uuid}/
class PodcastScreenView(drf_views.APIView):
    """A podcast show page for the new web app (v2 P4-L2)."""

    @extend_schema(
        operation_id="getPodcastScreen",
        description=(
            "The show page with its first 20 episodes and your plays of each. The "
            "first read refreshes the feed, as the page does. With `episode_page` "
            "above 1 it answers only that page of episodes (a "
            "`PodcastEpisodesPage`) and never refreshes the feed. 400 for another "
            "source, or when the page answers with a redirect (an iTunes id)." + _NOTE
        ),
        parameters=[
            OpenApiParameter(
                "episode_page",
                int,
                description="Page of 20 episodes (`episodes.next_page`); invalid is 1.",
            ),
        ],
        responses={
            200: PolymorphicProxySerializer(
                component_name="PodcastScreenOrEpisodesPage",
                serializers=[PodcastScreenSerializer, PodcastEpisodesPageSerializer],
                resource_type_field_name=None,
            ),
            400: DetailErrorSerializer,
            404: DetailErrorSerializer,
        },
    )
    def get(self, request, source, podcast_uuid):
        """Return the show page, or one page of its episodes."""
        if source not in PODCAST_SOURCES:
            return Response(
                {"detail": "Not a podcast source."}, status=HTTP.BAD_REQUEST
            )
        raw = request.query_params.get("episode_page", "")
        page = int(raw) if raw.isdigit() and int(raw) >= 1 else 1
        serializer = PodcastScreenSerializer if page == 1 else PodcastEpisodesPageSerializer
        return _media_screen(
            request, build_podcast_screen, serializer, source, podcast_uuid, page
        )


# /api/v1/details/podcast/show/{show_id}/
class PodcastShowScreenView(drf_views.APIView):
    """A podcast show page by its id, for a show with no uuid (v2 P4-P7)."""

    @extend_schema(
        operation_id="getPodcastShowScreen",
        description=(
            "The show page of GET details/podcast/<source>/<uuid>/, read by the show's id "
            "(Django's podcast/show/<id>/): Statistics links a show with no Pocket Casts "
            "uuid this way. `episode_page` above 1 answers that page of episodes only."
            + _NOTE
        ),
        parameters=[
            OpenApiParameter(
                "episode_page",
                int,
                description="Page of 20 episodes (`episodes.next_page`); invalid is 1.",
            ),
        ],
        responses={
            200: PolymorphicProxySerializer(
                component_name="PodcastShowScreenOrEpisodesPage",
                serializers=[PodcastScreenSerializer, PodcastEpisodesPageSerializer],
                resource_type_field_name=None,
            ),
            404: DetailErrorSerializer,
        },
    )
    def get(self, request, show_id):
        """Return the show page, or one page of its episodes."""
        raw = request.query_params.get("episode_page", "")
        page = int(raw) if raw.isdigit() and int(raw) >= 1 else 1
        serializer = PodcastScreenSerializer if page == 1 else PodcastEpisodesPageSerializer
        return _media_screen(
            request, build_podcast_show_screen_by_id, serializer, int(show_id), page
        )


# /api/v1/details/person/{source}/{person_id}/
class PersonScreenView(drf_views.APIView):
    """A person or author page for the new web app (v2 P4-C3)."""

    @extend_schema(
        operation_id="getPersonScreen",
        description=(
            "The person page: the person, your numbers with them, the titles you "
            "have watched, Known For and the filmography, built by the Django "
            "page's own builder. 400 for a source without person pages." + _NOTE
        ),
        responses={200: PersonScreenSerializer, 400: DetailErrorSerializer},
    )
    def get(self, request, source, person_id):
        """Return the person page."""
        with credentials.current_user_scope(request.user):
            data = build_person_screen(request._request, source, person_id)
        if isinstance(data, HttpResponse):
            return Response(
                {"detail": "Person pages are not available for this source."},
                status=HTTP.BAD_REQUEST,
            )
        return Response(PersonScreenSerializer(data).data, status=HTTP.OK)


# /api/v1/details/studio/{source}/{studio_id}/
class StudioScreenView(drf_views.APIView):
    """A studio or company page for the new web app (v2 P4-L3b)."""

    @extend_schema(
        operation_id="getStudioScreen",
        description=(
            "The studio page: the studio, its numbers and the titles it credits "
            "with your status, built by the Django page's own builder. IGDB "
            "studios read the provider (503 while it is unreachable)." + _NOTE
        ),
        responses={
            200: StudioScreenSerializer,
            404: DetailErrorSerializer,
            503: DetailErrorSerializer,
        },
    )
    def get(self, request, source, studio_id):
        """Return the studio page."""
        from django.http import Http404

        from app.providers import services

        try:
            with credentials.current_user_scope(request.user):
                data = build_studio_screen(request._request, source, studio_id)
        except Http404:
            return Response({"detail": "No such studio."}, status=HTTP.NOT_FOUND)
        except services.ProviderAPIError:
            return Response(
                {"detail": "The provider is not answering. Try again later."},
                status=HTTP.SERVICE_UNAVAILABLE,
            )
        return Response(StudioScreenSerializer(data).data, status=HTTP.OK)


# /api/v1/history/sessions/
class SessionsScreenView(drf_views.APIView):
    """The activity sessions dialog for the new web app (v2 P4-L3b)."""

    @extend_schema(
        operation_id="getSessionsScreen",
        description=(
            "The date-grouped activity of one title, as the page's activity "
            "history dialog lists it, newest day first, at most `max_days` days "
            "(`capped` when there are more). Filters: `media_type`, `media_id`, "
            "`source`, `season_number`, `podcast_show`, `album`, `artist`, "
            "`logging_style=sessions` (games, board games). Read only."
        ),
        parameters=[
            OpenApiParameter("media_type", str),
            OpenApiParameter("media_id", str),
            OpenApiParameter("source", str),
            OpenApiParameter("season_number", int),
            OpenApiParameter("podcast_show", int),
            OpenApiParameter("album", int),
            OpenApiParameter("artist", int),
            OpenApiParameter("logging_style", str),
        ],
        responses={200: SessionsScreenSerializer},
    )
    def get(self, request):
        """Return the sessions dialog."""
        return Response(
            SessionsScreenSerializer(build_sessions_screen(request._request)).data,
            status=HTTP.OK,
        )


# /api/v1/details/episode/{source}/{media_id}/{season_number}/{episode_number}/
class EpisodeScreenView(_TitlePageRead):
    """An episode page for the new web app (v2 P4-C3)."""

    @extend_schema(
        operation_id="getEpisodeScreen",
        description=(
            "The episode page: the episode, the season strip, guest stars and key "
            "crew, built by the Django page's own builder." + _NOTE
        ),
        parameters=[
            OpenApiParameter(
                "parent",
                str,
                description="`anime` for an anime filed as a series (its own bucket).",
            )
        ],
        responses={
            200: EpisodeScreenSerializer,
            404: DetailErrorSerializer,
            503: DetailErrorSerializer,
        },
    )
    def get(self, request, source, media_id, season_number, episode_number):
        """Return the episode page."""
        parent = "anime" if request.GET.get("parent") == "anime" else None
        from app.providers import services

        admit_signed_out(request)

        try:
            with credentials.current_user_scope(request.user):
                data = build_episode_screen(
                    request._request,
                    source,
                    media_id,
                    int(season_number),
                    int(episode_number),
                    parent,
                )
        except services.ProviderAPIError:
            return Response(
                {"detail": "The provider is not answering. Try again later."},
                status=HTTP.SERVICE_UNAVAILABLE,
            )
        if data is None:
            return Response({"detail": "No such episode."}, status=HTTP.NOT_FOUND)
        return Response(EpisodeScreenSerializer(data).data, status=HTTP.OK)


# /api/v1/details/comicissue/{source}/{media_id}/
class IssueScreenView(_TitlePageRead):
    """A comic issue page for the new web app."""

    @extend_schema(
        operation_id="getIssueScreen",
        description=(
            "The comic issue page: the cover, the volume it belongs to, issue "
            "number, cover date and synopsis, how many times you read it, the "
            "Details and Authors rows and the Collection section. 400 when the "
            "page answers with a redirect; the web opens the Django page." + _NOTE
        ),
        responses={
            200: IssueScreenSerializer,
            400: DetailErrorSerializer,
            404: DetailErrorSerializer,
            503: DetailErrorSerializer,
        },
    )
    def get(self, request, source, media_id):
        """Return the issue page."""
        from app.providers import services

        admit_signed_out(request)
        try:
            with credentials.current_user_scope(request.user):
                data = build_issue_screen(request._request, source, media_id)
        except services.ProviderAPIError:
            return Response(
                {"detail": "The provider is not answering. Try again later."},
                status=HTTP.SERVICE_UNAVAILABLE,
            )
        if isinstance(data, HttpResponse):
            return Response(_REDIRECTED, status=HTTP.BAD_REQUEST)
        return Response(IssueScreenSerializer(data).data, status=HTTP.OK)


# /api/v1/track/{media_type}/{source}/{media_id}/
class CalendarScreenView(drf_views.APIView):
    """The Calendar page for the web app (v2 P4-F)."""

    @extend_schema(
        operation_id="getCalendarScreen",
        description=(
            "The Django Calendar page's month (`month`, `year`): releases by local "
            "day as the page writes them, the month grid in the user's week start, "
            "the filter's types and statuses, and the iCal export options. `view` "
            "(grid or list) saves the user's layout, as on the page." + _NOTE
        ),
        responses={200: CalendarScreenSerializer},
    )
    def get(self, request):
        """Return the calendar screen."""
        data = build_calendar_screen(request._request)
        return Response(CalendarScreenSerializer(data).data, status=HTTP.OK)


class ListPageView(drf_views.APIView):
    """A manual list's page for the web app (v2 P4-I2).

    A public list opens signed out too, as the Django page does (P4-P4).
    """

    permission_classes = [SessionOrSignedOut]

    @extend_schema(
        operation_id="getListPage",
        description=(
            "The Django list page for `reference` (id or custom URL) with its own "
            "query: `q`, repeated `type` and `status`, `sort` and `direction`, "
            "`layout` (grid, table) and `page` (16 items); sort, statuses and "
            "layout are saved as the user's, as on the page. Cards and table "
            "cells match the Library's. A smart list adds `smart` (its saved rules, "
            "summary and builder options). A list the user cannot edit, or a "
            "missing one, answers `handled: false` and its Django page." + _NOTE
        ),
        parameters=[
            OpenApiParameter("q", str, required=False),
            OpenApiParameter("type", str, many=True, required=False),
            OpenApiParameter("status", str, many=True, required=False),
            OpenApiParameter("sort", str, required=False),
            OpenApiParameter("direction", str, required=False),
            OpenApiParameter("layout", str, required=False),
            OpenApiParameter("page", int, required=False),
        ],
        responses={200: ListPageSerializer},
    )
    def get(self, request, reference):
        """Return the list page."""
        data = build_list_detail_screen(request._request, reference)
        return Response(ListPageSerializer(data).data, status=HTTP.OK)


class ProfileScreenView(drf_views.APIView):
    """A user's profile for the web app (v2 P4-P3)."""

    # Signed-out visitors see it too, as on the Django page; tokens never.
    permission_classes = [SessionOrSignedOut]

    @extend_schema(
        operation_id="getProfileScreen",
        description=(
            "The Django profile page of `username`: their public lists, in "
            "sections by tag (Untagged last). Signed-out visitors may read it, "
            "as the page; no token may. An unknown username is a 404."
        ),
        responses={200: ProfileScreenSerializer, 404: DetailErrorSerializer},
    )
    def get(self, request, username):
        """Return the profile."""
        data = build_profile_screen(request._request, username)
        return Response(ProfileScreenSerializer(data).data, status=HTTP.OK)


class EpisodeOrderingScreenView(drf_views.APIView):
    """A tracked show's Episode ordering page for the web app (v2 P4-P1)."""

    @extend_schema(
        operation_id="getEpisodeOrderingScreen",
        description=(
            "The Django Episode ordering page for the user's tracked show `tv_id`: "
            "the active order and the orders its providers offer (asked of "
            "TMDB and TVDB, as the page does). A show outside the user's "
            "library is a 404. Previews and applies post `form_url`, which "
            "answers JSON for `Accept: application/json`." + _NOTE
        ),
        responses={200: EpisodeOrderingScreenSerializer},
    )
    def get(self, request, tv_id):
        """Return the Episode ordering page."""
        data = build_episode_ordering_screen(request._request, int(tv_id))
        return Response(EpisodeOrderingScreenSerializer(data).data, status=HTTP.OK)


class SettingsScreenView(drf_views.APIView):
    """A settings page for the web app (v2 P4-J)."""

    @extend_schema(
        operation_id="getSettingsScreen",
        description=(
            "The settings nav and one page (`account`, `appearance`, "
            "`notifications`, `sidebar`, `about`), read as the Django page reads "
            "it. Any other page answers `handled: false` with its Django URL. "
            "The web saves through the Django views' forms, which answer JSON "
            "for `Accept: application/json`." + _NOTE
        ),
        responses={200: SettingsScreenSerializer},
    )
    def get(self, request, page):
        """Return the settings page."""
        data = build_settings_screen(request._request, page)
        return Response(SettingsScreenSerializer(data).data, status=HTTP.OK)


class ListsScreenView(drf_views.APIView):
    """The Lists index for the web app (v2 P4-I)."""

    @extend_schema(
        operation_id="getListsScreen",
        description=(
            "The Django Lists page for `scope` (mine, shared), `q`, `media_type`, "
            "`sort` and `direction` (saved as the user's list sort, as on the page) "
            "and `page` (20 lists): counts, toolbar options, cards with their "
            "four-poster covers, and where the page's actions post." + _NOTE
        ),
        parameters=[
            OpenApiParameter("scope", str, required=False),
            OpenApiParameter("q", str, required=False),
            OpenApiParameter("media_type", str, required=False),
            OpenApiParameter("sort", str, required=False),
            OpenApiParameter("direction", str, required=False),
            OpenApiParameter("page", int, required=False),
        ],
        responses={200: ListsScreenSerializer},
    )
    def get(self, request):
        """Return the lists screen."""
        data = build_lists_screen(request._request)
        return Response(ListsScreenSerializer(data).data, status=HTTP.OK)


class StatisticsScreenView(drf_views.APIView):
    """The Statistics page for the web app (v2 P4-H)."""

    @extend_schema(
        operation_id="getStatisticsScreen",
        description=(
            "The Django Statistics page for the page's own query: `start-date` and "
            "`end-date` (YYYY-MM-DD, or `all` for All Time; without them the user's "
            "default range) and `compare` (previous_period, last_year, none). A "
            "predefined range is saved as the user's default, as on the page. H1: "
            "the controls, every type's summary and highlights, the Activity card, "
            "Activity History and Played Hours by Media Type, the preferences." + _NOTE
        ),
        parameters=[
            OpenApiParameter("start-date", str, required=False),
            OpenApiParameter("end-date", str, required=False),
            OpenApiParameter("compare", str, required=False),
        ],
        responses={200: StatisticsScreenSerializer},
    )
    def get(self, request):
        """Return the statistics screen."""
        data = build_statistics_screen(request._request)
        return Response(StatisticsScreenSerializer(data).data, status=HTTP.OK)


class StatisticsTalentView(drf_views.APIView):
    """The Statistics page's talent section for the web app (v2 P4-H3)."""

    @extend_schema(
        operation_id="getStatisticsTalent",
        description=(
            "The talent fragment's own context for `range_name` (a preset) or "
            "`start-date`/`end-date`, and `compare`: the Featured Repeat Player with "
            "their titles, Role Leaders, Studio Footprint, Top Genres and Era "
            "Spotlight, sorted by the user's saved sorts. `media_type` (tv, movie, "
            "anime, game) re-aggregates the leaders, player and studios for it; "
            "`person_source` and `person_id` feature that person." + _NOTE
        ),
        parameters=[
            OpenApiParameter("range_name", str, required=False),
            OpenApiParameter("start-date", str, required=False),
            OpenApiParameter("end-date", str, required=False),
            OpenApiParameter("compare", str, required=False),
            OpenApiParameter("media_type", str, required=False),
            OpenApiParameter("person_source", str, required=False),
            OpenApiParameter("person_id", str, required=False),
        ],
        responses={200: StatisticsTalentSerializer},
    )
    def get(self, request):
        """Return the talent section."""
        data = build_talent_screen(request._request)
        return Response(StatisticsTalentSerializer(data).data, status=HTTP.OK)


class DiscoverScreenView(drf_views.APIView):
    """The Discover page for the web app (v2 P4-G)."""

    @extend_schema(
        operation_id="getDiscoverScreen",
        description=(
            "The Django Discover page for `media_type` (saved as the user's last "
            "Discover type, as on the page; `hidden` is the Hidden view) and "
            "`show_more`: the type tabs, the hero, the rows with each card's "
            "quick-action fields for `/discover/action`, and the hidden items. "
            "`loading` is true while the rows rebuild in the background." + _NOTE
        ),
        parameters=[
            OpenApiParameter("media_type", str, required=False),
            OpenApiParameter("show_more", str, required=False),
        ],
        responses={200: DiscoverScreenSerializer},
    )
    def get(self, request):
        """Return the discover screen."""
        data = build_discover_screen(request._request)
        return Response(DiscoverScreenSerializer(data).data, status=HTTP.OK)


class DiscoverRowPageView(drf_views.APIView):
    """A Discover row's full list for the web app (its See All page)."""

    @extend_schema(
        operation_id="getDiscoverRowPage",
        description=(
            "A Discover row's full list, 24 titles at a time: the row's own "
            "titles first, then more from its source (Trakt, TMDB and the other "
            "providers). Rows ranked from the user's library end with what they "
            "ranked. A page can hold fewer titles, or none, and still have a "
            "`cursor`." + _NOTE
        ),
        parameters=[OpenApiParameter("cursor", str, required=False)],
        responses={200: DiscoverRowPageSerializer, 404: DetailErrorSerializer},
    )
    def get(self, request, media_type, row_key):
        """Return a page of the row's list."""
        data = build_discover_row(request._request, media_type, row_key)
        if data is None:
            return Response({"detail": "No such row."}, status=HTTP.NOT_FOUND)
        return Response(DiscoverRowPageSerializer(data).data, status=HTTP.OK)


class SearchScreenView(drf_views.APIView):
    """The Search page for the web app (v2 P4-M1)."""

    @extend_schema(
        operation_id="getSearchScreen",
        description=(
            "The Django Search page for `q`, `media_type`, `source` and `page` "
            "(saved as the user's last search type, as on the page): the type "
            "chips, the source options, the library matches, the provider "
            "results with their pagination, and the music groups. `error` is "
            "set when the provider is unavailable." + _NOTE
        ),
        parameters=[
            OpenApiParameter("q", str, required=False),
            OpenApiParameter("media_type", str, required=False),
            OpenApiParameter("source", str, required=False),
            OpenApiParameter("page", int, required=False),
        ],
        responses={200: SearchScreenSerializer},
    )
    def get(self, request):
        """Return the search screen."""
        data = build_search_screen(request._request)
        return Response(SearchScreenSerializer(data).data, status=HTTP.OK)


class SearchPaletteView(drf_views.APIView):
    """The shell's search palette for the web app (v2 P4-M2)."""

    @extend_schema(
        operation_id="getSearchPalette",
        description=(
            "The Django command palette's results for `q`: the pages whose "
            "name matches (Settings pages only once something is typed), up "
            "to eight saved-library matches across the user's sidebar types "
            "(from two characters), and the media type the online search "
            "hand-off uses (`media_type`, else the user's last search type, "
            "when it is a sidebar type; else the first one). URLs are Django "
            "paths." + _NOTE
        ),
        parameters=[
            OpenApiParameter("q", str, required=False),
            OpenApiParameter("media_type", str, required=False),
        ],
        responses={200: SearchPaletteSerializer},
    )
    def get(self, request):
        """Return the palette's results."""
        data = build_search_palette(request._request)
        return Response(SearchPaletteSerializer(data).data, status=HTTP.OK)


class HistoryScreenView(drf_views.APIView):
    """The History page for the web app (v2 P4-E)."""

    @extend_schema(
        operation_id="getHistoryScreen",
        description=(
            "The Django History page's days and rows: the month view (`year`, `m`) "
            "from the history cache, or a page (`page`) of a filtered view: "
            "`media_type` (comma-separated), `start-date`/`end-date`, "
            "`history_mode=release`, `month`+`day` (on this day), genre, title "
            "and person filters, `logging_style`. Each row as the page writes it, "
            "with the track dialog target for Edit tracking." + _NOTE
        ),
        responses={200: HistoryScreenSerializer},
    )
    def get(self, request):
        """Return the history screen."""
        data = build_history_screen(request._request)
        return Response(HistoryScreenSerializer(data).data, status=HTTP.OK)


class ActivityScreenView(drf_views.APIView):
    """A title's Activity History for the web app (v2 P4-D7)."""

    @extend_schema(
        operation_id="getActivityScreen",
        description=(
            "The Django Activity History dialog's timeline for a title or an "
            "episode: each entry's date, its changes, the play it describes "
            "(open the track dialog with `instance_id` to edit it) and where to "
            "DELETE it." + _NOTE
        ),
        parameters=[
            OpenApiParameter("season_number", int, description="Seasons and episodes."),
            OpenApiParameter("episode_number", int, description="Episodes."),
        ],
        responses={200: ActivityScreenSerializer, 400: DetailErrorSerializer},
    )
    def get(self, request, media_type, source, media_id):
        """Return the activity history."""
        if media_type not in (*TRACK_SCREEN_TYPES, *ACTIVITY_ONLY_TYPES):
            return Response(
                {"detail": "This media type has no web activity history yet."},
                status=HTTP.BAD_REQUEST,
            )
        numbers = {}
        for name in ("season_number", "episode_number"):
            value = request.query_params.get(name)
            if value is not None:
                if not value.isdigit():
                    return Response({"detail": f"{name} must be a number."}, status=HTTP.BAD_REQUEST)
                numbers[name] = int(value)
        data = build_activity_screen(request._request, media_type, source, media_id, **numbers)
        return Response(ActivityScreenSerializer(data).data, status=HTTP.OK)


class CollectionFormView(drf_views.APIView):
    """A title's collection dialog for the web app (the Django collection modal)."""

    @extend_schema(
        operation_id="getCollectionForm",
        description=(
            "The Django collection dialog for a title: its owned copies (a show "
            "lists them by season), the Add Copy form's fields and the custom "
            "fields. POST the fields with `item_id` to `save_url` as a form with "
            "`Accept: application/json`; POST to an entry's `remove_url` to remove "
            "it. A whole show or season adds every episode not collected yet."
            + _NOTE
        ),
        responses={
            200: TrackCollectionSerializer,
            400: DetailErrorSerializer,
            503: DetailErrorSerializer,
        },
    )
    def get(self, request, media_type, source, media_id):
        """Return the collection dialog."""
        from app.collection_views import build_collection_modal_context
        from app.providers import services

        # A comic issue's page has its Collection section too (the Django modal's).
        if media_type not in (*DETAIL_SCREEN_TYPES, MediaTypes.COMIC_ISSUE.value):
            return Response(
                {"detail": "This media type takes no collection data here."},
                status=HTTP.BAD_REQUEST,
            )
        try:
            context = build_collection_modal_context(
                request._request, source, media_type, media_id
            )
        except services.ProviderAPIError:
            return Response(
                {"detail": "The provider did not answer. Try again later."},
                status=HTTP.SERVICE_UNAVAILABLE,
            )
        return Response(
            TrackCollectionSerializer(collection_form(context)).data, status=HTTP.OK
        )


class TrackScreenView(drf_views.APIView):
    """The track dialog's General tab for the new web app (v2 P4-D1)."""

    @extend_schema(
        operation_id="getTrackScreen",
        description=(
            "The Django track dialog's form for a title: its fields in order with "
            "their values, choices and limits, the date shortcut, and where to "
            "post. Post the fields back to `save_url` (or `delete_url`, "
            "`rewatch.url`) as a form with `Accept: application/json`. The types "
            "the page's standard dialog edits (movies, shows, seasons, episodes, "
            "anime, manga, games, books, comics, comic issues, board games; "
            "`anime` also opens a TMDB show filed as anime, like the page). Music "
            "artists and albums as `artist|album/music/{id}`, podcast shows as "
            "`podcast/{source}/{podcast_uuid}`: the page's shared tracker dialog. "
            "400 for anything else (songs and podcast episodes keep the page's "
            "own dialog)." + _NOTE
        ),
        parameters=[
            OpenApiParameter("season_number", int, description="Seasons and episodes."),
            OpenApiParameter("episode_number", int, description="Episodes."),
            OpenApiParameter("instance_id", int, description="A specific play to edit."),
        ],
        responses={
            200: TrackScreenSerializer,
            400: DetailErrorSerializer,
            503: DetailErrorSerializer,
        },
    )
    def get(self, request, media_type, source, media_id):
        """Return the track form."""
        from app.providers import services

        if media_type in TRACKER_SCREEN_TYPES:
            with credentials.current_user_scope(request.user):
                context = tracker_context(request._request, media_type, source, media_id)
                if context is None:
                    return Response(
                        {"detail": "This title has no web track dialog yet."},
                        status=HTTP.BAD_REQUEST,
                    )
                data = build_tracker_screen(request._request, media_type, context)
            return Response(TrackScreenSerializer(data).data, status=HTTP.OK)
        if media_type not in TRACK_SCREEN_TYPES:
            return Response(
                {"detail": "This media type has no web track dialog yet."},
                status=HTTP.BAD_REQUEST,
            )

        def number(name):
            raw = request.query_params.get(name)
            return int(raw) if raw and raw.isdigit() else None

        season_number = number("season_number")
        episode_number = number("episode_number")
        if media_type in (MediaTypes.SEASON.value, MediaTypes.EPISODE.value) and season_number is None:
            return Response({"detail": "season_number is required."}, status=HTTP.BAD_REQUEST)
        if media_type == MediaTypes.EPISODE.value and episode_number is None:
            return Response({"detail": "episode_number is required."}, status=HTTP.BAD_REQUEST)
        try:
            with credentials.current_user_scope(request.user):
                data = build_track_screen(
                    request._request, media_type, source, media_id, season_number, episode_number
                )
        except services.ProviderAPIError:
            return Response(
                {"detail": "The provider is not answering. Try again later."},
                status=HTTP.SERVICE_UNAVAILABLE,
            )
        return Response(TrackScreenSerializer(data).data, status=HTTP.OK)


class CreateScreenView(drf_views.APIView):
    """The Create Custom Entry page for the web app (v2 P4-M3a)."""

    @extend_schema(
        operation_id="getCreateScreen",
        description=(
            "The choices the Django Create Custom Entry page draws its form "
            "from: every media type, the statuses (labelled with their stored "
            "values, as on the page) and the user's score scale. The form posts "
            "to the Django page (`POST /create`), which answers JSON for "
            "`Accept: application/json`." + _NOTE
        ),
        responses={200: CreateScreenSerializer},
    )
    def get(self, request):
        """Return the form's choices."""
        data = build_create_screen(request.user)
        return Response(CreateScreenSerializer(data).data, status=HTTP.OK)


class CreateParentsView(drf_views.APIView):
    """The Create Custom Entry page's parent search (v2 P4-M3a)."""

    @extend_schema(
        operation_id="getCreateParents",
        description=(
            "The user's manual TV shows (`kind=tv`, for a season) or seasons "
            "(`kind=season`, for an episode) whose title contains `q`: up to "
            "five, none below two characters, as the Django page's search."
            + _NOTE
        ),
        parameters=[
            OpenApiParameter("kind", str, enum=list(PARENT_KINDS), required=True),
            OpenApiParameter("q", str, required=False),
        ],
        responses={200: CreateParentsSerializer, 400: DetailErrorSerializer},
    )
    def get(self, request):
        """Return the matches."""
        kind = request.query_params.get("kind", "")
        if kind not in PARENT_KINDS:
            return Response({"detail": "kind must be tv or season."}, status=HTTP.BAD_REQUEST)
        results = build_create_parents(request.user, kind, request.query_params.get("q", ""))
        return Response(CreateParentsSerializer({"results": results}).data, status=HTTP.OK)


_LIST_MODE_PARAMETER = OpenApiParameter(
    "mode",
    str,
    enum=list(LIST_SEARCH_MODES),
    required=True,
    description="`add` (Add New Item, needs edit rights) or `recommend` "
    "(Add Recommendation, needs a list that takes recommendations).",
)


def _list_mode(request):
    mode = request.query_params.get("mode", "")
    return mode if mode in LIST_SEARCH_MODES else None


class ListSearchView(drf_views.APIView):
    """A list's Add New Item or Add Recommendation page (v2 P4-M3b/c)."""

    @extend_schema(
        operation_id="getListSearch",
        description=(
            "The Django Add New Item or Add Recommendation page for a list "
            "and its provider search for `q` (from two characters) in "
            "`media_type` (the user's enabled types; the first by default) "
            "at `page`: each result marked when the list already has it or "
            "it was already recommended. `error` is set when the provider is "
            "unavailable, or for a smart list's Add New Item. 404 when the "
            "user may not use the page." + _NOTE
        ),
        parameters=[
            _LIST_MODE_PARAMETER,
            OpenApiParameter("q", str, required=False),
            OpenApiParameter("media_type", str, required=False),
            OpenApiParameter("page", int, required=False),
        ],
        responses={
            200: ListSearchSerializer,
            400: DetailErrorSerializer,
            404: DetailErrorSerializer,
        },
    )
    def get(self, request, list_id):
        """Return the page and its search."""
        mode = _list_mode(request)
        if mode is None:
            return Response(
                {"detail": "mode must be add or recommend."},
                status=HTTP.BAD_REQUEST,
            )
        custom_list = list_for_mode(request, list_id, mode)
        data = build_list_search(request._request, custom_list, mode)
        return Response(ListSearchSerializer(data).data, status=HTTP.OK)


class ListSearchPreviewView(drf_views.APIView):
    """A search result's details dialog on those pages (v2 P4-M3b/c)."""

    @extend_schema(
        operation_id="getListSearchPreview",
        description=(
            "A search result's details as the Django preview dialog shows "
            "them (`media_type`, `media_id`, `source`), and whether the list "
            "already has it or it was already recommended. 503 when the "
            "provider cannot be reached." + _NOTE
        ),
        parameters=[
            _LIST_MODE_PARAMETER,
            OpenApiParameter("media_type", str, required=True),
            OpenApiParameter("media_id", str, required=True),
            OpenApiParameter("source", str, required=True),
        ],
        responses={
            200: ListPreviewSerializer,
            400: DetailErrorSerializer,
            404: DetailErrorSerializer,
            503: DetailErrorSerializer,
        },
    )
    def get(self, request, list_id):
        """Return the result's details."""
        mode = _list_mode(request)
        if mode is None:
            return Response(
                {"detail": "mode must be add or recommend."},
                status=HTTP.BAD_REQUEST,
            )
        custom_list = list_for_mode(request, list_id, mode)
        try:
            data = build_list_preview(request._request, custom_list, mode)
        except Exception:
            logger.exception("List search preview failed: list_id=%s", custom_list.id)
            return Response(
                {"detail": "Unable to load details right now. Please try again."},
                status=HTTP.SERVICE_UNAVAILABLE,
            )
        return Response(ListPreviewSerializer(data).data, status=HTTP.OK)


class TagsScreenView(drf_views.APIView):
    """The Tags page for the web app (v2 P4-O1)."""

    @extend_schema(
        operation_id="getTagsScreen",
        description=(
            "What the Django Tags page (`/tags`) draws: the user's tags with "
            "their item counts and, per Library type using each, a chip "
            "linking to that type's list filtered by the tag. Deleting a tag "
            "posts to the Django page (`POST /tag_delete`)." + _NOTE
        ),
        parameters=[OpenApiParameter("sort", str, enum=["name", "count"], required=False)],
        responses={200: TagsScreenSerializer},
    )
    def get(self, request):
        """Return the user's tags, sorted by name or by use."""
        data = build_tags_screen(request.user, request.query_params.get("sort", "name"))
        return Response(TagsScreenSerializer(data).data, status=HTTP.OK)


class CollectionScreenView(drf_views.APIView):
    """The Collection page for the web app (v2 P4-O2)."""

    @extend_schema(
        operation_id="getCollectionScreen",
        description=(
            "What the Django Collection page (`/collection/`) draws, one page "
            "(20) at a time: the search (`q`), the filters (`type`, `format`, "
            "`resolution`, `hdr`, `rating`, `completeness`; `all` is none), "
            "the sort and direction, the layout, the menus' choices and the "
            "entries with the partial-collection badge. A too-high `page` "
            "answers the last one, as the page." + _NOTE
        ),
        parameters=[
            OpenApiParameter("q", str, required=False),
            OpenApiParameter("type", str, required=False),
            OpenApiParameter("format", str, required=False),
            OpenApiParameter("resolution", str, required=False),
            OpenApiParameter("hdr", str, required=False),
            OpenApiParameter("rating", str, enum=["all", "rated", "not_rated"], required=False),
            OpenApiParameter(
                "completeness", str, enum=["all", "partial", "full"], required=False
            ),
            OpenApiParameter(
                "sort", str, enum=["collected_at", "title", "release_date"], required=False
            ),
            OpenApiParameter("direction", str, enum=["asc", "desc"], required=False),
            OpenApiParameter("layout", str, enum=["grid", "table"], required=False),
            OpenApiParameter("page", int, required=False),
        ],
        responses={200: CollectionScreenSerializer},
    )
    def get(self, request):
        """Return one page of the user's collection."""
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
        except ValueError:
            page = 1
        data = build_collection_screen(request.user, request.query_params, page)
        return Response(CollectionScreenSerializer(data).data, status=HTTP.OK)


class RecapScreenView(drf_views.APIView):
    """The Monthly recap page for the web app (v2 P4-O3)."""

    @extend_schema(
        operation_id="getRecapScreen",
        description=(
            "What the Django Monthly recap page (`/statistics/recap`) draws: "
            "the month's total time, play counts and top five per type, from "
            "the same statistics as Statistics. A bad or future `month` is the "
            "current one; `counting` says the month is still being built." + _NOTE
        ),
        parameters=[OpenApiParameter("month", str, required=False, description="YYYY-MM")],
        responses={200: RecapScreenSerializer},
    )
    def get(self, request):
        """Return the month's recap."""
        data = build_recap_screen(request.user, request.query_params.get("month", ""))
        return Response(RecapScreenSerializer(data).data, status=HTTP.OK)


class CollaboratorSearchSerializer(serializers.Serializer):
    """Usernames matching the search."""

    results = serializers.ListField(child=serializers.CharField())


class CollaboratorSearchView(drf_views.APIView):
    """The list form's collaborator search for the web app (v2 P4-O4)."""

    LIMIT = 20

    @extend_schema(
        operation_id="searchListCollaborators",
        description=(
            "Usernames containing `q`, as the Django list form's collaborator "
            "picker (select2, `username__icontains`, from one character) "
            "offers them; the signed-in user is left out. At most 20." + _NOTE
        ),
        parameters=[OpenApiParameter("q", str, required=False)],
        responses={200: CollaboratorSearchSerializer},
    )
    def get(self, request):
        """Return matching usernames."""
        query = (request.query_params.get("q") or "").strip()
        results = []
        if query:
            results = list(
                get_user_model()
                .objects.filter(username__icontains=query)
                .exclude(pk=request.user.pk)
                .order_by(Lower("username"), "username")
                .values_list("username", flat=True)[: self.LIMIT]
            )
        return Response({"results": results}, status=HTTP.OK)
