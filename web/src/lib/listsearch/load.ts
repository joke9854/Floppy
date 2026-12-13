import { error, redirect } from '@sveltejs/kit';
import { loadFailed } from '#lib/loadFailed.ts';
import { BASE } from '#lib/paths.ts';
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
	if (!response.ok) await loadFailed(response);
	const screen = (await response.json()) as ListSearchScreen;
	// A smart list takes no manual additions: back to the list, which says so
	// (Django's add_list_item_page redirect with its message).
	if (mode === 'add' && screen.list.smart) redirect(303, `${BASE}${screen.list.url}?notice=smart`);
	return { screen };
}
