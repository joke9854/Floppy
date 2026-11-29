import { error } from '@sveltejs/kit';
import { collectionQuery } from '#lib/collection/query.ts';
import type { CollectionScreen } from '#lib/collection/types.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
	// The Django Collection page's first 20 entries (v2 P4-O2); the page
	// loads the rest as it scrolls.
	const response = await fetch(`${url.origin}/api/v1/collection/screen/${collectionQuery(url.searchParams)}`);
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'Collection could not load.');
	return { screen: (await response.json()) as CollectionScreen };
};
