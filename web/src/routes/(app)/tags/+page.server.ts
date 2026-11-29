import { error } from '@sveltejs/kit';
import type { TagsScreen } from '#lib/tags/types.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
	// The Django Tags page (v2 P4-O1), sorted by name or by use.
	const sort = url.searchParams.get('sort') === 'count' ? 'count' : 'name';
	const response = await fetch(`${url.origin}/api/v1/tags/screen/?sort=${sort}`);
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'Tags could not load.');
	return { screen: (await response.json()) as TagsScreen };
};
