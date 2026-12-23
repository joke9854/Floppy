import { BASE } from '#lib/paths.ts';
import { detailHref, libraryHref } from '#lib/shell/nav.ts';
import type { PastSearch } from './history.ts';

/** How many past searches the palette lists; the Search page has them all. */
const PAST = 6;

/**
 * The search palette (P4-M2): GET /api/v1/search/palette/, the Django
 * command palette's results. Typed here until the generated client is
 * refreshed.
 */
export interface PalettePage {
	group: string;
	title: string;
	url: string;
}

export interface PaletteMatch {
	title: string;
	subtitle: string | null;
	image: string | null;
	url: string;
}

export interface PaletteResults {
	query: string;
	media_type: string;
	media_type_label: string;
	pages: PalettePage[];
	library: PaletteMatch[];
	history: PastSearch[];
}

export type PaletteOption = {
	id: string;
	kind: 'past' | 'library' | 'page' | 'online';
	group: string | null;
	title: string;
	subtitle: string | null;
	image: string | null;
	href: string;
	/** A past search's own id. */
	past?: number;
};

export function paletteUrl(query: string, mediaType: string): string {
	const params = new URLSearchParams({ q: query });
	if (mediaType) params.set('media_type', mediaType);
	return `/api/v1/search/palette/?${params}`;
}

/**
 * Where a palette link opens: Home, the Calendar and the Library on the web,
 * the rest as `detailHref` maps them (Django pages without a web screen stay
 * Django's).
 */
export function paletteHref(url: string, base: string = BASE): string {
	if (url === '/') return `${base}/`;
	if (/^\/calendar\/?$/.test(url)) return `${base}/calendar`;
	const library = /^\/medialist\/([^/?#]+)\/?$/.exec(url);
	if (library) return libraryHref(decodeURIComponent(library[1]), base);
	return detailHref(url, base);
}

/** The web Search page for `query` (the palette's "Search online"). */
export function onlineHref(query: string, mediaType: string, base: string = BASE): string {
	const params = new URLSearchParams({ q: query });
	if (mediaType) params.set('media_type', mediaType);
	return `${base}/search?${params}`;
}

/**
 * The palette's options in order: past searches until something is typed, then,
 * as the Django palette lists them, library matches, then the pages by group, then the online search once something is
 * typed.
 */
export function paletteOptions(results: PaletteResults, onlineLabel: string, base: string = BASE): PaletteOption[] {
	const options: PaletteOption[] = results.history.slice(0, PAST).map((search) => ({
		id: `ct-palette-past-${search.id}`,
		kind: 'past',
		group: null,
		title: search.query,
		subtitle: search.media_type_label,
		image: null,
		href: onlineHref(search.query, search.media_type, base),
		past: search.id
	}));
	results.library.forEach((match, i) =>
		options.push({
			id: `ct-palette-library-${i}`,
			kind: 'library',
			group: null,
			title: match.title,
			subtitle: match.subtitle,
			image: match.image,
			href: paletteHref(match.url, base)
		})
	);
	results.pages.forEach((page, i) =>
		options.push({
			id: `ct-palette-page-${i}`,
			kind: 'page',
			group: page.group,
			title: page.title,
			subtitle: null,
			image: null,
			href: paletteHref(page.url, base)
		})
	);
	if (results.query)
		options.push({
			id: 'ct-palette-online',
			kind: 'online',
			group: null,
			title: onlineLabel,
			subtitle: null,
			image: null,
			href: onlineHref(results.query, results.media_type, base)
		});
	return options;
}
