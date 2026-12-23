# FORK: user-settings endpoints under /api/v1/user/ mirroring the web
# settings pages. URL wiring lives in fork_urls.py.
import json
import logging
from http import HTTPStatus as HTTP  # noqa: N814

from django.core.exceptions import ValidationError
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers
from rest_framework import views as drf_views
from rest_framework.response import Response

from app import cache_utils, history_cache, statistics_cache
from app.media_list_entry_grouping import ENTRY_GROUPING_PREFERENCE_FIELDS
from app.models import Item
from users.appearance import parse_detail_layouts
from users.forms import NotificationSettingsForm
from users.views import SIDEBAR_MEDIA_TYPES

from .contract_serializers import DetailErrorSerializer

logger = logging.getLogger(__name__)

# Preference fields whose values are validated against the User model
# field's own choices (same vocabulary the web preferences page uses).
_CHOICE_PREFERENCE_FIELDS = (
    "date_format",
    "time_format",
    "week_start_day",
    "activity_history_view",
    "duration_format",
    "game_logging_style",
    "mobile_grid_layout",
    "progress_card_layout",
    "status_icon_style",
    "media_card_subtitle_display",
    "title_display_preference",
    "top_talent_sort_by",
    "rating_scale",
    "anime_library_mode",
    "quick_season_update_mobile",
    "session_duration",
    "scrobble_watched_percent",
    "statistics_compare_mode",
    "genre_sort_by",
    "studio_sort_by",
    "sidebar_style",
    "floating_sidebar",
)

_BOOLEAN_PREFERENCE_FIELDS = (
    "hide_completed_recommendations",
    "hide_zero_rating",
    "progress_bar",
    "book_comic_manga_progress_percentage",
    "auto_pause_in_progress_enabled",
    "obfuscate_episodes",
    "clickable_media_cards",
    "stats_split_tv_anime",
    *ENTRY_GROUPING_PREFERENCE_FIELDS.values(),
)

# Most pinned watch providers, and longest provider name, a PATCH may set.
MAX_PINNED_PROVIDERS = 100
MAX_PROVIDER_NAME_LENGTH = 200

# Fields whose change requires the web view's statistics-cache refresh.
_STATS_SENSITIVE_FIELDS = {
    "rating_scale",
    "top_talent_sort_by",
    "week_start_day",
    "duration_format",
    "stats_split_tv_anime",
}

# Fields the web Statistics settings dialog also rebuilds every cached day for.
_STATS_DAY_FIELDS = {
    "rating_scale",
    "week_start_day",
    "duration_format",
    "stats_split_tv_anime",
}

# Fields the media lists read when grouping repeat entries.
_GROUPING_FIELDS = set(ENTRY_GROUPING_PREFERENCE_FIELDS.values())


def _field_choices(user, field_name):
    field = user._meta.get_field(field_name)
    return [choice[0] for choice in (field.choices or [])]


def _serialize_preferences(user):
    payload = {}
    for field in _CHOICE_PREFERENCE_FIELDS + _BOOLEAN_PREFERENCE_FIELDS:
        payload[field] = getattr(user, field)
    payload["pinned_watch_providers"] = list(user.pinned_watch_providers or [])
    payload["detail_page_layouts"] = dict(user.detail_page_layouts or {})
    return payload


def _clean_pinned_providers(value):
    """Return (provider names, error) for a pinned-providers list."""
    if not isinstance(value, list) or len(value) > MAX_PINNED_PROVIDERS:
        return None, (
            "pinned_watch_providers must be a list of at most "
            f"{MAX_PINNED_PROVIDERS} provider names."
        )
    names = []
    for raw in value:
        name = raw.strip() if isinstance(raw, str) else ""
        if not name or len(name) > MAX_PROVIDER_NAME_LENGTH:
            return None, "Each pinned provider must be a non-empty name."
        if name not in names:
            names.append(name)
    return names, None


class UserPreferencesValuesSerializer(serializers.Serializer):
    """Current value of every exposed preference."""

    date_format = serializers.CharField()
    time_format = serializers.CharField()
    week_start_day = serializers.CharField()
    activity_history_view = serializers.CharField()
    duration_format = serializers.CharField()
    game_logging_style = serializers.CharField()
    mobile_grid_layout = serializers.CharField()
    progress_card_layout = serializers.CharField()
    status_icon_style = serializers.CharField()
    media_card_subtitle_display = serializers.CharField()
    title_display_preference = serializers.CharField()
    top_talent_sort_by = serializers.CharField()
    rating_scale = serializers.CharField()
    anime_library_mode = serializers.CharField()
    quick_season_update_mobile = serializers.CharField()
    session_duration = serializers.IntegerField()
    scrobble_watched_percent = serializers.IntegerField()
    hide_completed_recommendations = serializers.BooleanField()
    hide_zero_rating = serializers.BooleanField()
    progress_bar = serializers.BooleanField()
    book_comic_manga_progress_percentage = serializers.BooleanField()
    auto_pause_in_progress_enabled = serializers.BooleanField()
    obfuscate_episodes = serializers.BooleanField()
    clickable_media_cards = serializers.BooleanField()
    statistics_compare_mode = serializers.CharField()
    genre_sort_by = serializers.CharField()
    studio_sort_by = serializers.CharField()
    sidebar_style = serializers.CharField()
    floating_sidebar = serializers.CharField()
    stats_split_tv_anime = serializers.BooleanField()
    movie_show_each_play = serializers.BooleanField(
        help_text="Show each play of a movie as its own row instead of grouping.",
    )
    anime_show_each_play = serializers.BooleanField()
    manga_show_each_play = serializers.BooleanField()
    game_show_each_play = serializers.BooleanField()
    book_show_each_play = serializers.BooleanField()
    pinned_watch_providers = serializers.ListField(
        child=serializers.CharField(),
        help_text=(
            "Watch-provider names shown first in filter menus, in order. A PATCH "
            "replaces the whole list."
        ),
    )
    detail_page_layouts = serializers.DictField(
        help_text=(
            "Ordered visible sections per detail-page family and zone, as the "
            "web Appearance settings save them. A PATCH replaces the whole value."
        ),
    )


class UserPreferencesResponseSerializer(serializers.Serializer):
    """Preference values plus the valid choices for the choice fields."""

    preferences = UserPreferencesValuesSerializer()
    choices = serializers.DictField(
        child=serializers.ListField(child=serializers.JSONField()),
        help_text="Valid values keyed by choice-preference field name.",
    )


class UserPreferencesUpdateRequestSerializer(UserPreferencesValuesSerializer):
    """Body for changing preferences; send only the fields to change."""

    def __init__(self, *args, **kwargs):
        """Make every field optional."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = False


class UserPreferencesUpdateResponseSerializer(serializers.Serializer):
    """Preferences after a partial update."""

    preferences = UserPreferencesValuesSerializer()
    updated_fields = serializers.ListField(
        child=serializers.CharField(),
        help_text="Sorted names of the fields whose stored value changed.",
    )


class UserPreferencesInvalidChoiceSerializer(serializers.Serializer):
    """Body of a 400 for an invalid preference value."""

    detail = serializers.CharField()
    choices = serializers.ListField(
        child=serializers.JSONField(),
        required=False,
        help_text="Valid values; present for invalid choice fields only.",
    )


class LibraryTypeSerializer(serializers.Serializer):
    """One entry of the Library switch."""

    media_type = serializers.CharField()
    label = serializers.CharField()


class UserSidebarSerializer(serializers.Serializer):
    """Enabled state per sidebar media type, and the Library switch."""

    media_types = serializers.DictField(child=serializers.BooleanField())
    library = LibraryTypeSerializer(
        many=True,
        read_only=True,
        help_text=(
            "The enabled types in the user's sidebar order, with their names, as "
            "the web's Library switch shows them (TV Seasons folds into TV Shows "
            "while both are on)."
        ),
    )
    sidebar_style = serializers.CharField(
        read_only=True,
        help_text="The desktop sidebar style: attached or floating.",
    )
    floating_sidebar = serializers.CharField(
        read_only=True,
        help_text="How the floating sidebar shows its labels: hover, expanded or icons.",
    )
    mobile_grid_layout = serializers.CharField(
        read_only=True,
        help_text="Posters across on phones: compact (3) or comfortable (2).",
    )
    status_icon_style = serializers.CharField(
        read_only=True,
        help_text="How a title's status shows on its poster: pill, tab, line or top_tab.",
    )
    progress_bar = serializers.BooleanField(
        read_only=True,
        help_text="Whether posters show the title's progress.",
    )


class UserSidebarUpdateResponseSerializer(serializers.Serializer):
    """User fields changed by a sidebar update."""

    updated_fields = serializers.ListField(child=serializers.CharField())


class UserNotificationsSerializer(serializers.Serializer):
    """Notification settings."""

    notification_urls = serializers.CharField(allow_blank=True)
    daily_digest_enabled = serializers.BooleanField()
    release_notifications_enabled = serializers.BooleanField()
    premiere_notifications_enabled = serializers.BooleanField()


class UserNotificationsUpdateSerializer(UserNotificationsSerializer):
    """Notification settings to change; omitted fields keep their value."""

    notification_urls = serializers.CharField(allow_blank=True, required=False)
    daily_digest_enabled = serializers.BooleanField(required=False)
    release_notifications_enabled = serializers.BooleanField(required=False)
    premiere_notifications_enabled = serializers.BooleanField(required=False)


class NotificationExclusionSerializer(serializers.Serializer):
    """An item excluded from notifications."""

    item_id = serializers.IntegerField()
    title = serializers.CharField()
    media_type = serializers.CharField()


class NotificationExclusionListSerializer(serializers.Serializer):
    """Items excluded from notifications."""

    results = NotificationExclusionSerializer(many=True)


class NotificationExclusionRequestSerializer(serializers.Serializer):
    """Item to add to or remove from the exclusion list."""

    item_id = serializers.IntegerField()


class NotificationExclusionResultSerializer(serializers.Serializer):
    """Exclusion state of an item after the change."""

    item_id = serializers.IntegerField()
    excluded = serializers.BooleanField()


class NotificationTestResponseSerializer(serializers.Serializer):
    """Result of sending a test notification."""

    sent = serializers.BooleanField()


class TokenResponseSerializer(serializers.Serializer):
    """The newly issued API token."""

    token = serializers.CharField()


# /api/v1/user/preferences/
class UserPreferencesView(drf_views.APIView):
    """Read or update user preferences (mirrors the web preferences page)."""

    @extend_schema(responses={200: UserPreferencesResponseSerializer})
    def get(self, request):
        """Return the current preference values and valid choices."""
        choices = {
            field: _field_choices(request.user, field)
            for field in _CHOICE_PREFERENCE_FIELDS
        }
        return Response(
            {"preferences": _serialize_preferences(request.user), "choices": choices},
            status=HTTP.OK,
        )

    @extend_schema(
        request=UserPreferencesUpdateRequestSerializer,
        responses={
            200: UserPreferencesUpdateResponseSerializer,
            400: OpenApiResponse(
                UserPreferencesInvalidChoiceSerializer,
                description="Invalid choice or non-boolean value.",
            ),
            403: OpenApiResponse(
                DetailErrorSerializer,
                description="Demo accounts are view-only.",
            ),
        },
    )
    def patch(self, request):
        """Update only the preference fields present in the request body.

        Omitted fields keep their stored value. Clients that change one
        preference, such as the header theme toggle, therefore do not need to
        echo the rest of the form back.
        """
        user = request.user
        if user.is_demo:
            return Response(
                {"detail": "This section is view-only for demo accounts."},
                status=HTTP.FORBIDDEN,
            )

        fields_to_update = []
        changed = set()
        for field in _CHOICE_PREFERENCE_FIELDS:
            if field not in request.data:
                continue
            value = request.data[field]
            valid = _field_choices(user, field)
            if value not in valid:
                return Response(
                    {"detail": f"Invalid value for {field}.", "choices": valid},
                    status=HTTP.BAD_REQUEST,
                )
            if getattr(user, field) != value:
                setattr(user, field, value)
                fields_to_update.append(field)
                changed.add(field)

        for field in _BOOLEAN_PREFERENCE_FIELDS:
            if field not in request.data:
                continue
            value = request.data[field]
            if not isinstance(value, bool):
                return Response(
                    {"detail": f"{field} must be a boolean."},
                    status=HTTP.BAD_REQUEST,
                )
            if getattr(user, field) != value:
                setattr(user, field, value)
                fields_to_update.append(field)
                changed.add(field)

        if "pinned_watch_providers" in request.data:
            names, error = _clean_pinned_providers(
                request.data["pinned_watch_providers"],
            )
            if error:
                return Response({"detail": error}, status=HTTP.BAD_REQUEST)
            if list(user.pinned_watch_providers or []) != names:
                user.pinned_watch_providers = names
                fields_to_update.append("pinned_watch_providers")
                changed.add("pinned_watch_providers")

        if "detail_page_layouts" in request.data:
            try:
                layouts = parse_detail_layouts(
                    json.dumps(request.data["detail_page_layouts"]),
                )
            except ValidationError as error:
                return Response(
                    {"detail": error.messages[0]},
                    status=HTTP.BAD_REQUEST,
                )
            if (user.detail_page_layouts or {}) != layouts:
                user.detail_page_layouts = layouts
                fields_to_update.append("detail_page_layouts")
                changed.add("detail_page_layouts")

        if fields_to_update:
            user.save(update_fields=fields_to_update)
            user.refresh_from_db()
            # Cache side effects mirrored from the web preferences view.
            if "game_logging_style" in changed:
                history_cache.invalidate_history_cache(user.id)
                history_cache.schedule_history_refresh(
                    user.id,
                    user.game_logging_style,
                    debounce_seconds=0,
                )
            if "rating_scale" in changed:
                history_cache.invalidate_history_cache(
                    user.id,
                    force=True,
                    logging_styles=("sessions", "repeats"),
                )
            if changed & _STATS_DAY_FIELDS:
                statistics_cache.invalidate_all_statistics_days(
                    user.id,
                    reason="statistics_preferences_changed",
                )
            if changed & _STATS_SENSITIVE_FIELDS:
                statistics_cache.invalidate_statistics_cache(user.id)
                statistics_cache.schedule_all_ranges_refresh(
                    user.id,
                    debounce_seconds=0,
                )
            if changed & _GROUPING_FIELDS:
                cache_utils.clear_media_list_cache_for_user(user.id)

        return Response(
            {
                "preferences": _serialize_preferences(user),
                "updated_fields": sorted(fields_to_update),
            },
            status=HTTP.OK,
        )


# /api/v1/user/sidebar/
class UserSidebarView(drf_views.APIView):
    """Read or update media-type visibility (mirrors the sidebar page)."""

    @extend_schema(responses={200: UserSidebarSerializer})
    def get(self, request):
        """Return the enabled state per media type, and the Library switch."""
        from app.templatetags.app_tags import ct_library_types

        return Response(
            {
                "media_types": {
                    media_type: getattr(
                        request.user,
                        f"{media_type}_enabled",
                        False,
                    )
                    for media_type in SIDEBAR_MEDIA_TYPES
                },
                "library": [
                    {"media_type": entry["media_type"], "label": str(entry["display_name"])}
                    for entry in ct_library_types(request.user)["types"]
                ],
                "sidebar_style": request.user.sidebar_style,
                "floating_sidebar": request.user.floating_sidebar,
                "mobile_grid_layout": request.user.mobile_grid_layout,
                "status_icon_style": request.user.status_icon_style,
                "progress_bar": request.user.progress_bar,
            },
            status=HTTP.OK,
        )

    @extend_schema(
        request=UserSidebarSerializer,
        responses={
            200: UserSidebarUpdateResponseSerializer,
            400: DetailErrorSerializer,
            403: DetailErrorSerializer,
        },
    )
    def put(self, request):
        """Set the enabled state for the provided media types."""
        user = request.user
        if user.is_demo:
            return Response(
                {"detail": "This section is view-only for demo accounts."},
                status=HTTP.FORBIDDEN,
            )
        updates = request.data.get("media_types")
        if not isinstance(updates, dict):
            return Response(
                {"detail": "'media_types' must be an object of booleans."},
                status=HTTP.BAD_REQUEST,
            )
        fields_to_update = []
        for media_type, enabled in updates.items():
            if media_type not in SIDEBAR_MEDIA_TYPES:
                return Response(
                    {"detail": f"Unknown media type: {media_type}"},
                    status=HTTP.BAD_REQUEST,
                )
            if not isinstance(enabled, bool):
                return Response(
                    {"detail": f"{media_type} must map to a boolean."},
                    status=HTTP.BAD_REQUEST,
                )
            field = f"{media_type}_enabled"
            if getattr(user, field) != enabled:
                setattr(user, field, enabled)
                fields_to_update.append(field)
        if fields_to_update:
            user.save(update_fields=fields_to_update)
        return Response(
            {"updated_fields": sorted(fields_to_update)},
            status=HTTP.OK,
        )


# /api/v1/user/notifications/
class UserNotificationsView(drf_views.APIView):
    """Read or update notification settings (mirrors the web page)."""

    @extend_schema(responses={200: UserNotificationsSerializer})
    def get(self, request):
        """Return notification settings and excluded items."""
        return Response(
            {
                "notification_urls": request.user.notification_urls,
                "daily_digest_enabled": request.user.daily_digest_enabled,
                "release_notifications_enabled": (
                    request.user.release_notifications_enabled
                ),
                "premiere_notifications_enabled": (
                    request.user.premiere_notifications_enabled
                ),
            },
            status=HTTP.OK,
        )

    @extend_schema(
        request=UserNotificationsUpdateSerializer,
        responses={200: UserNotificationsSerializer, 400: DetailErrorSerializer},
    )
    def patch(self, request):
        """Update notification settings via the web form's validation."""
        data = {
            "notification_urls": request.data.get(
                "notification_urls",
                request.user.notification_urls,
            ),
            "daily_digest_enabled": request.data.get(
                "daily_digest_enabled",
                request.user.daily_digest_enabled,
            ),
            "release_notifications_enabled": request.data.get(
                "release_notifications_enabled",
                request.user.release_notifications_enabled,
            ),
            # The form saves all four fields: left out, the premiere digest
            # was cleaned to False and turned off by every PATCH.
            "premiere_notifications_enabled": request.data.get(
                "premiere_notifications_enabled",
                request.user.premiere_notifications_enabled,
            ),
        }
        form = NotificationSettingsForm(data, instance=request.user)
        if not form.is_valid():
            return Response(
                {"detail": "Invalid notification settings.", "errors": form.errors},
                status=HTTP.BAD_REQUEST,
            )
        form.save()
        return Response(data, status=HTTP.OK)


# /api/v1/user/notifications/exclusions/
class UserNotificationExclusionsView(drf_views.APIView):
    """Manage the notification exclusion list."""

    @extend_schema(responses={200: NotificationExclusionListSerializer})
    def get(self, request):
        """Return excluded items."""
        return Response(
            {
                "results": [
                    {
                        "item_id": item.id,
                        "title": item.title,
                        "media_type": item.media_type,
                    }
                    for item in request.user.notification_excluded_items.all()
                ],
            },
            status=HTTP.OK,
        )

    @extend_schema(
        request=NotificationExclusionRequestSerializer,
        responses={
            200: NotificationExclusionResultSerializer,
            404: DetailErrorSerializer,
        },
    )
    def post(self, request):
        """Exclude an item from notifications."""
        item = Item.objects.filter(id=request.data.get("item_id")).first()
        if item is None:
            return Response({"detail": "Item not found."}, status=HTTP.NOT_FOUND)
        request.user.notification_excluded_items.add(item)
        return Response({"item_id": item.id, "excluded": True}, status=HTTP.OK)

    @extend_schema(
        request=NotificationExclusionRequestSerializer,
        responses={
            200: NotificationExclusionResultSerializer,
            404: DetailErrorSerializer,
        },
    )
    def delete(self, request):
        """Remove an item from the exclusion list."""
        item = Item.objects.filter(id=request.data.get("item_id")).first()
        if item is None:
            return Response({"detail": "Item not found."}, status=HTTP.NOT_FOUND)
        request.user.notification_excluded_items.remove(item)
        return Response({"item_id": item.id, "excluded": False}, status=HTTP.OK)


# /api/v1/user/notifications/test/
class UserNotificationTestView(drf_views.APIView):
    """Send a test notification (mirrors the web test_notification view)."""

    @extend_schema(
        request=None,
        responses={
            200: NotificationTestResponseSerializer,
            400: DetailErrorSerializer,
            502: DetailErrorSerializer,
        },
    )
    def post(self, request):
        """Send the test message to all configured Apprise URLs."""
        # Imported here, not at module scope: apprise loads its whole notification
        # plugin registry on import, and that cost lands in every long-lived
        # process that merely imports this module.
        import apprise

        notification_urls = [
            url.strip()
            for url in request.user.notification_urls.splitlines()
            if url.strip()
        ]
        if not notification_urls:
            return Response(
                {"detail": "No notification URLs configured."},
                status=HTTP.BAD_REQUEST,
            )
        apobj = apprise.Apprise()
        for url in notification_urls:
            apobj.add(url)
        try:
            result = apobj.notify(
                title="Floppy Test Notification",
                body=(
                    "<p>This is a test notification from Floppy.</p>"
                    "<p>If you're seeing this, "
                    "your notifications are working correctly!</p>"
                ),
                body_format=apprise.NotifyFormat.HTML,
            )
        except Exception:
            logger.exception("Test notification failed")
            return Response(
                {"detail": "Failed to send test notification."},
                status=HTTP.BAD_GATEWAY,
            )
        if not result:
            return Response(
                {"detail": "Failed to send test notification."},
                status=HTTP.BAD_GATEWAY,
            )
        return Response({"sent": True}, status=HTTP.OK)


# /api/v1/user/token/regenerate/
class UserTokenRegenerateView(drf_views.APIView):
    """Rotate the user's API/webhook/calendar token.

    WARNING: the old token — including the credential used for this very
    request — stops working immediately, and webhook/iCal URLs built from
    it must be updated.
    """

    @extend_schema(request=None, responses={200: TokenResponseSerializer})
    def post(self, request):
        """Regenerate and return the new token once."""
        request.user.regenerate_token()
        return Response({"token": request.user.token}, status=HTTP.OK)
