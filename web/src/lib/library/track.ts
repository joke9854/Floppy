import { openTrack } from '#lib/track/open.svelte.ts';
import type { components } from '#lib/api/client.ts';

type Track = components['schemas']['LibraryTrackTarget'];

/**
 * Edit tracking from a Library card (B5): what the page's own track button
 * opens, in the web dialog; else the Django page. Shared by the card's menu
 * and its hover buttons, which both load on first use.
 */
export function editTracking(track: Track | null, url: string) {
	if (!track) {
		location.href = url;
		return;
	}
	openTrack({
		mediaType: track.media_type,
		source: track.source,
		mediaId: track.media_id,
		season: track.season_number,
		instanceId: track.instance_id
	});
}
