import type { components } from '#lib/api/client.ts';
import { djangoWrite } from '#lib/csrf.ts';

/** A past search: its text and the type it was last searched in. */
export type PastSearch = components['schemas']['SearchHistoryEntry'];

const PATH = '/api/v1/search/history/';

async function rows(answer: Promise<Response>): Promise<PastSearch[]> {
	const response = await answer;
	if (!response.ok) throw new Error(String(response.status));
	return ((await response.json()) as components['schemas']['SearchHistory']).history;
}

/** Each write answers with the history as it is now, newest first. */
export const recordSearch = (query: string, media_type: string) =>
	rows(djangoWrite(PATH, 'POST', { query, media_type }));
export const deleteSearch = (id: number) => rows(djangoWrite(`${PATH}${id}/`, 'DELETE'));
export const clearSearches = () => rows(djangoWrite(PATH, 'DELETE'));
