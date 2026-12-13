/**
 * A list's Add New Item and Add Recommendation pages (P4-M3b/c):
 * GET /api/v1/lists/<id>/search/ and .../search/preview/. Typed here until
 * the generated client is refreshed.
 */
export type ListSearchMode = 'add' | 'recommend';

export interface ListSearchResult {
	title: string;
	year: string | null;
	image: string;
	media_type: string;
	source: string;
	media_id: string;
	status: string | null;
	status_label: string | null;
	already_in_list: boolean;
	already_recommended: boolean;
}

export interface ListSearchScreen {
	list: { id: number; name: string; url: string; smart: boolean };
	mode: ListSearchMode;
	media_types: { value: string; label: string }[];
	media_type: string;
	query: string;
	page: number;
	total_pages: number;
	error: string | null;
	results: ListSearchResult[];
}

export interface ListPreview {
	title: string;
	media_type: string;
	media_type_label: string;
	media_id: string;
	source: string;
	image: string;
	date: string | null;
	has_score: boolean;
	score: string | null;
	score_count: string | null;
	genres: string[];
	synopsis: string | null;
	details: { label: string; value: string }[];
	studios: string[];
	already_in_list: boolean;
	already_recommended: boolean;
}

/** The page's own URL for a search: empty parts are left out. */
export function listSearchQuery(params: { q?: string; media_type?: string; page?: number }): string {
	const query = new URLSearchParams();
	if (params.q) query.set('q', params.q);
	if (params.media_type) query.set('media_type', params.media_type);
	if (params.page && params.page > 1) query.set('page', String(params.page));
	const text = query.toString();
	return text ? `?${text}` : '';
}

export function previewUrl(listId: number, mode: ListSearchMode, result: ListSearchResult): string {
	const query = new URLSearchParams({
		mode,
		media_type: result.media_type,
		media_id: result.media_id,
		source: result.source
	});
	return `/api/v1/lists/${listId}/search/preview/?${query}`;
}

/** The Django view a mode posts to (it answers JSON for the web). */
export function submitPath(listId: number, mode: ListSearchMode): string {
	return mode === 'add' ? `/list/${listId}/add/submit` : `/list/${listId}/recommend/submit`;
}

/** The fields the Django preview dialog's form posts. */
export function submitFields(mode: ListSearchMode, preview: ListPreview, note: string): Record<string, string> {
	const fields: Record<string, string> = {
		media_id: preview.media_id,
		media_type: preview.media_type,
		source: preview.source
	};
	if (mode === 'add') {
		fields.season_number = '';
		fields.episode_number = '';
	} else {
		fields.note = note;
	}
	return fields;
}
