import { error } from '@sveltejs/kit';
import type { EpisodeOrderingScreen } from '#lib/episodeorder/form.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, params, url }) => {
	// The Django Episode ordering page's choices (v2 P4-P1).
	const response = await fetch(`${url.origin}/api/v1/tv/${params.id}/episode-ordering/screen/`);
	if (response.status === 404) error(404, 'This show is not in your library.');
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'Episode ordering could not load.');
	return { screen: (await response.json()) as EpisodeOrderingScreen };
};
