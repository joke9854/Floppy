"""The web Monthly recap page (v2 P4-O3).

`GET /api/v1/statistics/recap/screen/?month=YYYY-MM` returns what the Django
page (`statistics_recap.html`) draws, from the same helper (`build_recap`):
the month, its total time, the play counts, the top five per type, whether
the month's statistics are still being counted, and the months either side.
"""

from __future__ import annotations

from rest_framework import serializers

from app.statistics_views import build_recap


def build_recap_screen(user, month: str) -> dict:
    """Return the recap page for ``user`` and ``month`` ("YYYY-MM")."""
    return build_recap(user, month)


class RecapScreenPlaySerializer(serializers.Serializer):
    """One type's play count (only types played that month)."""

    media_type = serializers.CharField()
    label = serializers.CharField()
    count = serializers.IntegerField()


class RecapScreenTopEntrySerializer(serializers.Serializer):
    """A title in a top-five list."""

    title = serializers.CharField()
    duration = serializers.CharField(allow_blank=True)
    episodes = serializers.IntegerField(help_text="Episodes watched; 0 for a movie.")
    plays = serializers.IntegerField()


class RecapScreenTopSerializer(serializers.Serializer):
    """A type's top five ("Top Movies")."""

    label = serializers.CharField(help_text="The type, plural (`Movies`).")
    entries = RecapScreenTopEntrySerializer(many=True)


class RecapScreenCardSerializer(serializers.Serializer):
    """The recap card."""

    month = serializers.CharField(help_text="YYYY-MM")
    month_label = serializers.CharField()
    total_time = serializers.CharField()
    plays = RecapScreenPlaySerializer(many=True)
    top = RecapScreenTopSerializer(many=True)


class RecapScreenSerializer(serializers.Serializer):
    """The Monthly recap page."""

    recap = RecapScreenCardSerializer()
    counting = serializers.BooleanField(
        help_text="The month's statistics are still being built in the background."
    )
    previous_month = serializers.CharField()
    next_month = serializers.CharField(
        allow_null=True, help_text="Null for the current month."
    )
