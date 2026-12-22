import { error } from '@sveltejs/kit';
import { rowApiPath, type DiscoverRowPage } from '#lib/discover/types.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url, params }) => {
	const response = await fetch(`${url.origin}${rowApiPath(params.type, params.row)}`);
	if (response.status === 404) error(404, 'No such Discover row.');
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'Discover could not load.');
	return { list: (await response.json()) as DiscoverRowPage };
};
