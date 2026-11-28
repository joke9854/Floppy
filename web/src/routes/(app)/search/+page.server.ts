import { error } from '@sveltejs/kit';
import type { SearchScreen } from '#lib/search/types.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url, depends }) => {
	depends('floppy:search');
	// One call: the Django Search page's own context (v2 P4-M1). A
	// `media_type` saves the user's last search type, as on the page.
	const response = await fetch(`${url.origin}/api/v1/search/screen/${url.search}`);
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'Search could not load.');
	return { screen: (await response.json()) as SearchScreen };
};
