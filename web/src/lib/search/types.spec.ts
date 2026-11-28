import { describe, expect, it } from 'vitest';
import { searchQuery, sourceLabel } from './types.ts';

describe('searchQuery', () => {
	it('keeps the query, type, source and page, and leaves out what is empty', () => {
		expect(searchQuery({})).toBe('');
		expect(searchQuery({ q: 'the matrix', media_type: 'movie' })).toBe('?q=the+matrix&media_type=movie');
		expect(searchQuery({ q: 'a&b', media_type: 'tv', source: 'tmdb', page: 3 })).toBe(
			'?q=a%26b&media_type=tv&source=tmdb&page=3'
		);
		expect(searchQuery({ q: 'x', media_type: 'tv', source: null, page: 1 })).toBe('?q=x&media_type=tv');
	});
});

describe('sourceLabel', () => {
	it('shows a short source as its code and a long one by name', () => {
		expect(sourceLabel({ value: 'tmdb', label: 'TMDB' })).toBe('TMDB');
		expect(sourceLabel({ value: 'mal', label: 'MyAnimeList' })).toBe('MAL');
		expect(sourceLabel({ value: 'openlibrary', label: 'Open Library' })).toBe('Open Library');
	});
});
