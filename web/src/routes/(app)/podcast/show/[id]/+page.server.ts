import { error } from '@sveltejs/kit';
import { podcastShowApiPath, type PodcastScreen } from '#lib/details/media.ts';
import type { PageServerLoad } from './$types';

/** A podcast show by its id (Django's podcast/show/<id>/, P4-P7): the podcast page, read by id. */
export const load: PageServerLoad = async ({ fetch, url, params }) => {
	const response = await fetch(`${url.origin}${podcastShowApiPath(params.id)}`);
	if (!response.ok) {
		error(response.status >= 500 ? 503 : response.status, 'This page could not load.');
	}
	return { screen: (await response.json()) as PodcastScreen, byId: true };
};
