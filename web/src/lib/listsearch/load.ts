import { error } from '@sveltejs/kit';
import type { ListSearchMode, ListSearchScreen } from './types.ts';

/** Load a list's Add New Item or Add Recommendation page (P4-M3b/c). */
export async function loadListSearch(
	fetch: typeof globalThis.fetch,
	url: URL,
	ref: string,
	mode: ListSearchMode
): Promise<{ screen: ListSearchScreen }> {
	// The pages take the list's id, as the Django ones.
	if (!/^\d+$/.test(ref)) error(404, 'Not found');
	const query = new URLSearchParams(url.search);
	query.set('mode', mode);
	const response = await fetch(`${url.origin}/api/v1/lists/${ref}/search/?${query}`);
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'This page could not load.');
	return { screen: (await response.json()) as ListSearchScreen };
}
