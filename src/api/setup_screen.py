"""The first-run setup wizard for the web (v2 P4-P6).

Each step is drawn from the Django wizard's own page builder
(``users.onboarding_views.*_page``), so the queues and transitions stay
Django's: a builder that advances answers a redirect, which this read passes
on as ``redirect`` for the web to follow. The step forms post to the Django
step views, which answer JSON for the web (``answers_json``, ``location``).

Connecting a service and setting up its realtime integration happen on the
web's Settings > Import and Integrations pages (``?open=<tag>&onboarding=1``),
as the Django wizard does for a source it cannot connect inline; a connect
there records the source on the wizard (``_integration_redirect``).
"""

from __future__ import annotations

import re
from urllib.parse import urlencode

from django.http import HttpResponse
from django.urls import reverse
from rest_framework import serializers

from app.templatetags import app_tags
from users.templatetags.user_tags import source_name

# The web paths under /setup and the Django step each one draws.
_SERVICES = re.compile(r"^services/(\d+)$")


def _source(source) -> dict:
    return {"slug": source.slug, "name": source_name(source.slug), "setup_kind": source.setup_kind}


def _progress(page: dict) -> list[dict]:
    """Return the wizard's step header (onboarding/_layout.html): each step and its state."""
    done = set(page.get("onboarding_completed_steps") or [])
    active = page.get("onboarding_active_step")
    return [
        {
            "slug": slug,
            "label": str(label),
            "state": "active" if slug == active else "done" if slug in done else "todo",
        }
        for slug, label in page.get("onboarding_steps") or []
    ]


def _import_url(source) -> str:
    """Return Settings > Import with the source open, in the wizard's focused view."""
    query = urlencode({"open": source.slug, "onboarding": 1})
    return f"{reverse('import_data')}?{query}"


def _integration_url(source) -> str:
    """Return Settings > Integrations with the source's integration open, for the wizard."""
    query = urlencode({"open": source.integration_tag or source.slug, "onboarding": 1})
    return f"{reverse('integrations')}?{query}"


def _run_state(run) -> str:
    """import_status.html's chip: queued (no run yet), done, importing, failed or cancelled."""
    if run is None:
        return "queued"
    return {"completed": "done", "running": "importing", "failed": "failed"}.get(run.status, "cancelled")


def build_setup_screen(request, path: str) -> dict:
    """Return the setup step at the web ``path`` (``/setup/<path>``), or where to go instead."""
    from users import onboarding_views as wizard

    user = request.user
    if user.is_demo:
        # _blocked_for_demo: no persisted wizard for the demo account.
        return {"step": "", "redirect": reverse("home"), "message": "Guided setup isn't available for demo accounts."}
    path = path.strip("/")
    if path in ("resume", "restart"):
        # Django's own GETs: where the user left off, or back to the start
        # (Settings > Import's "Run guided setup").
        view = wizard.onboarding_resume if path == "resume" else wizard.onboarding_restart
        return {"step": "", "redirect": view(request)["Location"]}

    services = _SERVICES.match(path)
    if path == "":
        step, page = "media_types", wizard.media_types_page(request)
    elif services:
        step, page = "services", wizard.services_page(request, int(services.group(1)))
    elif path == "services/summary":
        step, page = "services_summary", wizard.services_summary_page(request)
    elif path == "connect":
        step, page = "service_setup", wizard.service_setup_page(request)
    elif path == "integrations":
        step, page = "integration_setup", wizard.integration_setup_page(request)
    elif path == "import-status":
        step, page = "import_status", wizard.import_status_page(request)
    else:
        return {"step": "", "redirect": reverse("onboarding_resume")}
    if isinstance(page, HttpResponse):
        return {"step": "", "redirect": page["Location"]}

    screen = {"step": step, "redirect": "", "steps": _progress(page)}
    if step == "media_types":
        enabled = set(user.get_enabled_media_types())
        screen["media_types"] = [
            {
                "value": media_type,
                "label": str(app_tags.media_type_readable_plural(media_type)),
                "enabled": media_type in enabled,
            }
            for media_type in page["media_types"]
        ]
        screen["save_url"] = reverse("onboarding_media_types")
    elif step == "services":
        number = page["step_number"]
        screen["services"] = {
            "media_type": page["current_media_type"],
            "media_type_label": str(app_tags.media_type_readable_plural(page["current_media_type"])),
            "candidates": [_source(source) for source in page["candidates"]],
            "selected": sorted(page["already_selected"]),
            "step_number": number,
            "step_total": page["step_total"],
            "is_last_step": page["is_last_step"],
        }
        screen["save_url"] = reverse("onboarding_services", args=[number - 1])
    elif step == "services_summary":
        screen["summary"] = {
            "media_type_count": page["media_type_count"],
            "sources": [_source(source) for source in page["selected_sources"]],
        }
        screen["save_url"] = reverse("onboarding_services_summary")
    elif step == "service_setup":
        source = page["current_source"]
        screen["connect"] = {
            "source": _source(source),
            "remaining_count": page["remaining_count"],
            "import_url": _import_url(source),
            "skip_url": reverse("onboarding_skip_service", args=[source.slug]),
        }
    elif step == "integration_setup":
        source = page["current_source"]
        screen["integration"] = {
            "source": _source(source),
            "remaining_count": page["remaining_count"],
            "integrations_url": _integration_url(source),
            "skip_url": reverse("onboarding_skip_integration", args=[source.slug]),
        }
    elif step == "import_status":
        screen["imports"] = [
            {**_source(item["source"]), "state": _run_state(item["run"])}
            for item in page["connected_sources"]
        ]
        screen["save_url"] = reverse("onboarding_import_status")
    return screen


# --- serializers -------------------------------------------------------------


class SetupStepSerializer(serializers.Serializer):
    """A step in the wizard header."""

    slug = serializers.CharField()
    label = serializers.CharField()
    state = serializers.ChoiceField(choices=["done", "active", "todo"])


class SetupMediaTypeSerializer(serializers.Serializer):
    """A media type to track (step 1)."""

    value = serializers.CharField()
    label = serializers.CharField()
    enabled = serializers.BooleanField()


class SetupSourceSerializer(serializers.Serializer):
    """An import source the wizard offers."""

    slug = serializers.CharField()
    name = serializers.CharField()
    setup_kind = serializers.CharField(help_text="oauth, api_key, host_url, credentials or upload.")


class SetupServicesSerializer(serializers.Serializer):
    """Step 2: the apps offered for one media type."""

    media_type = serializers.CharField()
    media_type_label = serializers.CharField()
    candidates = SetupSourceSerializer(many=True)
    selected = serializers.ListField(child=serializers.CharField())
    step_number = serializers.IntegerField()
    step_total = serializers.IntegerField()
    is_last_step = serializers.BooleanField()


class SetupSummarySerializer(serializers.Serializer):
    """Step 3: what is about to be tracked and connected."""

    media_type_count = serializers.IntegerField()
    sources = SetupSourceSerializer(many=True)


class SetupConnectSerializer(serializers.Serializer):
    """Step 4: the next source to connect."""

    source = SetupSourceSerializer()
    remaining_count = serializers.IntegerField()
    import_url = serializers.CharField(help_text="Settings > Import with this source open (?onboarding=1).")
    skip_url = serializers.CharField(help_text="POST (form, Accept: application/json) to skip it.")


class SetupIntegrationSerializer(serializers.Serializer):
    """Step 5: the next realtime integration to set up."""

    source = SetupSourceSerializer()
    remaining_count = serializers.IntegerField()
    integrations_url = serializers.CharField(help_text="Settings > Integrations with it open (?onboarding=1).")
    skip_url = serializers.CharField(help_text="POST (form, Accept: application/json) to skip it.")


class SetupImportSerializer(SetupSourceSerializer):
    """Step 6: a connected source and its latest import."""

    state = serializers.ChoiceField(choices=["queued", "importing", "done", "failed", "cancelled"])


class SetupScreenSerializer(serializers.Serializer):
    """One step of the setup wizard, or where to go instead."""

    step = serializers.CharField(
        help_text="media_types, services, services_summary, service_setup, integration_setup or "
        "import_status; empty with `redirect`."
    )
    redirect = serializers.CharField(
        allow_blank=True,
        help_text="Where the wizard sends this request instead (a Django path: /setup/... or /).",
    )
    message = serializers.CharField(required=False)
    steps = SetupStepSerializer(many=True, required=False)
    save_url = serializers.CharField(required=False, help_text="The step's form (POST, Accept: application/json).")
    media_types = SetupMediaTypeSerializer(many=True, required=False)
    services = SetupServicesSerializer(required=False)
    summary = SetupSummarySerializer(required=False)
    connect = SetupConnectSerializer(required=False)
    integration = SetupIntegrationSerializer(required=False)
    imports = SetupImportSerializer(many=True, required=False)
