"""A tracked show's Episode ordering page for the web app (v2 P4-P1).

The choices come from the Django page's own helpers (`app.episode_order_views`),
so the web lists the same orders. Previewing and applying post the Django
form, which answers JSON for `Accept: application/json`.
"""

from django.urls import reverse
from rest_framework import serializers

from app import episode_order_views
from app.templatetags import app_tags

ORIGINAL_ORDER = "Original numbering"


def build_episode_ordering_screen(request, tv_id: int) -> dict:
    """Return the page's choices; a show outside the user's library is a 404."""
    tv = episode_order_views.owned_tv(request.user, tv_id)
    orders, errors = episode_order_views.available_orders(tv, request.user)
    active = tv.active_episode_order
    return {
        "tv_id": tv.pk,
        "title": tv.item.title,
        "show_url": app_tags.media_url(tv.item),
        "current_order": active.label if active else ORIGINAL_ORDER,
        "orders": [
            {"provider": row["provider"], "key": row["key"], "label": row["label"]}
            for row in orders
        ],
        "provider_errors": errors,
        "form_url": reverse("episode_ordering_settings", args=[tv.pk]),
    }


class EpisodeOrderChoiceSerializer(serializers.Serializer):
    """An order a provider has for the series."""

    provider = serializers.CharField(help_text="tmdb or tvdb.")
    key = serializers.CharField()
    label = serializers.CharField()


class EpisodeOrderingScreenSerializer(serializers.Serializer):
    """The Episode ordering page before a preview."""

    tv_id = serializers.IntegerField()
    title = serializers.CharField()
    show_url = serializers.CharField(help_text="The show's page.")
    current_order = serializers.CharField(help_text=f"The active order's label, or {ORIGINAL_ORDER!r}.")
    orders = EpisodeOrderChoiceSerializer(many=True)
    provider_errors = serializers.ListField(child=serializers.CharField())
    form_url = serializers.CharField(
        help_text=(
            "The Django form. Post `provider` and `key` for a preview, or "
            "`action=apply` with `order_id`, `token` and the per-viewing fields."
        ),
    )
