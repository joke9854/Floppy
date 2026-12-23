"""The user's search history, for the web Search page and palette.

The web app records a search once its results page is on screen. The Search
screen itself does not: a link to it also loads on hover, and each of its type
chips loads it again. The history follows the account, newest first, one entry
per title whatever its case or media type.
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework import status as http
from rest_framework import views as drf_views
from rest_framework.response import Response

from app.models import MediaTypes
from app.templatetags import app_tags
from users.models import SearchHistoryEntry

#: How many searches an account keeps; the oldest leave first.
MAX_ENTRIES = 20

_MAX_QUERY = SearchHistoryEntry._meta.get_field("query").max_length


def _type_label(media_type) -> str:
    try:
        return str(app_tags.media_type_readable_plural(media_type)) if media_type else ""
    except (ValueError, KeyError):
        return ""


def history_rows(user) -> list[dict]:
    """Return the user's searches, newest first."""
    if not user.is_authenticated:
        return []
    return [
        {
            "id": entry.pk,
            "query": entry.query,
            "media_type": entry.media_type,
            "media_type_label": _type_label(entry.media_type),
        }
        for entry in user.search_history.all()[:MAX_ENTRIES]
    ]


def record_search(user, query, media_type="") -> None:
    """Put a search at the top of the user's history, replacing the same title's."""
    query = " ".join(str(query or "").split())
    if not query or len(query) > _MAX_QUERY:
        return
    if media_type not in MediaTypes.values:
        media_type = ""
    with transaction.atomic():
        entries = list(user.search_history.all())
        # Compared here: SQLite only ignores the case of ASCII letters.
        same = [e.pk for e in entries if e.query.casefold() == query.casefold()]
        kept = [e.pk for e in entries if e.pk not in same]
        user.search_history.filter(pk__in=same + kept[MAX_ENTRIES - 1 :]).delete()
        user.search_history.create(
            query=query, media_type=media_type, searched_at=timezone.now()
        )


class SearchHistoryEntrySerializer(serializers.Serializer):
    """A past search."""

    id = serializers.IntegerField()
    query = serializers.CharField()
    media_type = serializers.CharField(
        allow_blank=True, help_text="The type it was last searched in; blank when unknown."
    )
    media_type_label = serializers.CharField(allow_blank=True)


class SearchHistorySerializer(serializers.Serializer):
    """The user's past searches, newest first."""

    history = SearchHistoryEntrySerializer(many=True)


class SearchHistoryRecordSerializer(serializers.Serializer):
    """A search to put in the history."""

    query = serializers.CharField(max_length=_MAX_QUERY)
    media_type = serializers.CharField(required=False, allow_blank=True, default="")


def _answer(user) -> Response:
    return Response(
        SearchHistorySerializer({"history": history_rows(user)}).data, status=http.HTTP_200_OK
    )


class SearchHistoryView(drf_views.APIView):
    """The user's search history: add a search, or clear it."""

    @extend_schema(
        operation_id="recordSearch",
        description=(
            "Puts a search at the top of the user's history (the web app posts it "
            "once the results are on screen). The same title moves up instead of "
            "showing twice. Answers with the history. Web app only."
        ),
        request=SearchHistoryRecordSerializer,
        responses={200: SearchHistorySerializer},
    )
    def post(self, request):
        """Record a search."""
        data = SearchHistoryRecordSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        record_search(request.user, **data.validated_data)
        return _answer(request.user)

    @extend_schema(
        operation_id="clearSearchHistory",
        description="Deletes the user's whole search history. Web app only.",
        responses={200: SearchHistorySerializer},
    )
    def delete(self, request):
        """Clear the history."""
        request.user.search_history.all().delete()
        return _answer(request.user)


class SearchHistoryEntryView(drf_views.APIView):
    """One search in the user's history."""

    @extend_schema(
        operation_id="deleteSearchHistoryEntry",
        description=(
            "Deletes one search from the user's history; one that is already gone "
            "is no error. Answers with the history. Web app only."
        ),
        responses={200: SearchHistorySerializer},
    )
    def delete(self, request, entry_id):
        """Delete one search."""
        request.user.search_history.filter(pk=entry_id).delete()
        return _answer(request.user)
