/**
 * The Search screen (P4-M1): GET /api/v1/search/screen/, the Django Search
 * page's own context. Typed here until the generated client is refreshed.
 */
import type { PastSearch } from './history.ts';

export interface SearchOption {
	value: string;
	label: string;
}

export interface SearchRow {
	title: string;
	meta: string;
	image: string;
	url: string;
	tracked: boolean;
	status: string | null;
	status_label: string | null;
	state_line: string | null;
	track: { media_type: string; source: string; media_id: string };
}

export interface SearchMusic {
	local_artists: {
		total: number;
		rows: { name: string; image: string | null; url: string; status: string | null; score: string | null }[];
	};
	local_albums: {
		total: number;
		rows: {
			title: string;
			subtitle: string | null;
			image: string | null;
			url: string;
			status: string | null;
			score: string | null;
		}[];
	};
	online_artists: {
		name: string;
		subtitle: string | null;
		disambiguation: string | null;
		image: string | null;
		url: string | null;
	}[];
	online_releases: { title: string; subtitle: string | null; image: string | null; url: string | null }[];
}

export interface SearchScreen {
	query: string;
	media_type: string;
	search_types: SearchOption[];
	source: string | null;
	source_options: SearchOption[];
	error: string | null;
	local: { total: number; limit: number; rows: SearchRow[] };
	results: { page: number; total_pages: number; total_results: number; pages: (number | null)[]; rows: SearchRow[] };
	music: SearchMusic | null;
	history: PastSearch[];
}

/** The page's query string: empty values and page 1 are left out. */
export function searchQuery(params: {
	q?: string;
	media_type?: string;
	source?: string | null;
	page?: number;
}): string {
	const query = new URLSearchParams();
	if (params.q) query.set('q', params.q);
	if (params.media_type) query.set('media_type', params.media_type);
	if (params.source) query.set('source', params.source);
	if (params.page && params.page > 1) query.set('page', String(params.page));
	const text = query.toString();
	return text ? `?${text}` : '';
}

/** A source chip reads as its code when short ("TMDB"), else its name, as the Django page. */
export function sourceLabel(option: SearchOption): string {
	return option.value.length <= 4 ? option.value.toUpperCase() : option.label;
}
