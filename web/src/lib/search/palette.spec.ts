import { describe, expect, it } from 'vitest';
import { onlineHref, paletteHref, paletteOptions, paletteUrl, type PaletteResults } from './palette.ts';

describe('paletteHref', () => {
	it('opens Home, the Calendar, the Library and web pages on the web', () => {
		expect(paletteHref('/', '/next')).toBe('/next/');
		expect(paletteHref('/calendar', '/next')).toBe('/next/calendar');
		expect(paletteHref('/medialist/movie', '/next')).toBe('/next/library/movie');
		expect(paletteHref('/discover', '/next')).toBe('/next/discover');
		expect(paletteHref('/settings/appearance', '/next')).toBe('/next/settings/appearance');
		expect(paletteHref('/create', '/next')).toBe('/next/create');
		expect(paletteHref('/tags', '/next')).toBe('/next/tags');
		expect(paletteHref('/collection/', '/next')).toBe('/next/collection/');
		expect(paletteHref('/collection/?type=movie', '/next')).toBe('/next/collection/?type=movie');
		expect(paletteHref('/tags?sort=count', '/next')).toBe('/next/tags?sort=count');
		expect(paletteHref('/details/tmdb/movie/238/the-godfather', '/next')).toBe(
			'/next/details/tmdb/movie/238/the-godfather'
		);
	});

	it('keeps Django pages without a web screen', () => {
		expect(paletteHref('/collection/add/', '/next')).toBe('/collection/add/');
		expect(paletteHref('/collection/12/update/', '/next')).toBe('/collection/12/update/');
		expect(paletteHref('/collection/movie/', '/next')).toBe('/collection/movie/');
	});
});

describe('the online search', () => {
	it('links the web Search page with the hand-off type', () => {
		expect(onlineHref('the godfather', 'movie', '/next')).toBe('/next/search?q=the+godfather&media_type=movie');
		expect(onlineHref('a&b', '', '/next')).toBe('/next/search?q=a%26b');
		expect(paletteUrl('x', '')).toBe('/api/v1/search/palette/?q=x');
		expect(paletteUrl('x', 'tv')).toBe('/api/v1/search/palette/?q=x&media_type=tv');
	});
});

describe('paletteOptions', () => {
	const results: PaletteResults = {
		query: 'god',
		media_type: 'movie',
		media_type_label: 'Movies',
		pages: [{ group: 'Go to', title: 'Home', url: '/' }],
		library: [{ title: 'The Godfather', subtitle: 'Movie', image: null, url: '/details/tmdb/movie/238/the-godfather' }],
		history: []
	};

	it('lists library matches, then pages, then the online search', () => {
		const options = paletteOptions(results, 'Search online', '/next');
		expect(options.map((o) => [o.kind, o.href])).toEqual([
			['library', '/next/details/tmdb/movie/238/the-godfather'],
			['page', '/next/'],
			['online', '/next/search?q=god&media_type=movie']
		]);
		expect(options[1].group).toBe('Go to');
		expect(new Set(options.map((o) => o.id)).size).toBe(3);
	});

	it('starts with the latest past searches, each in the type it was searched in', () => {
		const history = Array.from({ length: 9 }, (_, i) => ({
			id: i + 1,
			query: `title ${i}`,
			media_type: 'book',
			media_type_label: 'Books'
		}));
		const options = paletteOptions({ ...results, query: '', library: [], history }, 'Search online', '/next');
		expect(options.map((o) => o.kind)).toEqual([...Array(6).fill('past'), 'page']);
		expect(options[0]).toMatchObject({ past: 1, subtitle: 'Books', href: '/next/search?q=title+0&media_type=book' });
	});

	it('leaves out the online search until something is typed', () => {
		const options = paletteOptions({ ...results, query: '', library: [] }, 'Search online', '/next');
		expect(options.map((o) => o.kind)).toEqual(['page']);
	});
});
