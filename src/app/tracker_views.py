"""Quick status and rating for artist, album and podcast show trackers.

Their track dialog posts a whole form, which would clear the score, dates and
notes a partial post leaves out. These change one field only, as `media_status`
does for a title's entry: the web detail pages' status menu and rating chip.
"""

import logging

from django.contrib import messages
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext
from django.views.decorators.http import require_POST

from app import cache_utils, helpers
from app.models import (
    Album,
    AlbumTracker,
    Artist,
    ArtistTracker,
    Podcast,
    PodcastShow,
    PodcastShowTracker,
    Status,
)
from app.score_views import tracker_score_from_post

logger = logging.getLogger(__name__)

# kind -> (model, tracker model, the tracker's field, the model's name field)
TRACKER_KINDS = {
    "artist": (Artist, ArtistTracker, "artist", "name"),
    "album": (Album, AlbumTracker, "album", "title"),
    "podcast": (PodcastShow, PodcastShowTracker, "show", "title"),
}


def sync_podcast_statuses(user, show, status):
    """Give a show's listened episodes its tracker's status.

    Home and the Library read the episode-level `Podcast.status`, not the show
    tracker, so the two are kept in step.
    """
    updated = Podcast.objects.filter(user=user, show=show).update(status=status)
    if updated:
        cache_utils.clear_media_list_cache_for_user(user.id)
        cache_utils.clear_home_row_cache_for_user(user.id)


@require_POST
@helpers.answers_json
def tracker_status(request, kind, object_id):
    """Set an artist's, album's or show's status, adding its tracker if needed."""
    status = request.POST.get("status", "")
    if kind not in TRACKER_KINDS or status not in Status.values:
        return HttpResponseBadRequest("Invalid status.")
    model, tracker_model, field, name_field = TRACKER_KINDS[kind]
    target = get_object_or_404(model, id=object_id)
    tracker, created = tracker_model.objects.get_or_create(
        user=request.user,
        **{field: target},
        defaults={"status": status},
    )
    if created or tracker.status != status:
        tracker.status = status
        tracker.save()
        if kind == "podcast":
            sync_podcast_statuses(request.user, target, status)
        messages.success(
            request,
            gettext("%(title)s: %(status)s.")
            % {
                "title": getattr(target, name_field),
                "status": tracker.get_status_display(),
            },
        )
    return HttpResponse(status=204)


@require_POST
def update_podcast_show_score(request, show_id):
    """Update the user's score for a podcast show."""
    show = get_object_or_404(PodcastShow, id=show_id)
    tracker, _ = PodcastShowTracker.objects.get_or_create(user=request.user, show=show)
    score, problem = tracker_score_from_post(request, tracker)
    if problem:
        return problem
    tracker.score = score
    tracker.save()
    logger.info("%s score updated to %s", show, score)
    return JsonResponse(
        {
            "success": True,
            "score": request.user.format_score_for_display(score)
            if score is not None
            else None,
        }
    )
