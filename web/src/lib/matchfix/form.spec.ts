import { describe, expect, it } from 'vitest';
import { conflictValue, destinationPath, mappingText, parseMapping, playCount, slugify } from './form.ts';

describe('fix match form', () => {
	it('adds plays and episode watches as the Django page does', () => {
		expect(playCount({ movie_plays: 2, episodes: 3, collections: 1 })).toBe(5);
		expect(playCount({})).toBe(0);
	});

	it('writes the mapping with sorted keys and reads back only an object', () => {
		const text = mappingText({ '1:2': { season: 1, episode: 2 }, '1:1': { season: 1, episode: 1 } });
		expect(text).toBe('{"1:1":{"season":1,"episode":1},"1:2":{"season":1,"episode":2}}');
		expect(parseMapping(text)).toEqual({ '1:1': { season: 1, episode: 1 }, '1:2': { season: 1, episode: 2 } });
		expect(parseMapping('')).toEqual({});
		expect(parseMapping('[1]')).toBeNull();
		expect(parseMapping('{oops')).toBeNull();
	});

	it('prints an empty conflict value as a dash', () => {
		expect(conflictValue(null)).toBe('—');
		expect(conflictValue(8)).toBe('8');
	});

	it("builds the destination's details path like Django's slugify", () => {
		expect(slugify("Amélie's Café: Part 2")).toBe('amelies-cafe-part-2');
		expect(destinationPath({ source: 'tmdb', media_type: 'movie', media_id: '194', title: 'Amélie' })).toBe(
			'/details/tmdb/movie/194/amelie'
		);
		expect(destinationPath({ source: 'tmdb', media_type: 'tv', media_id: '1', title: '東京' })).toBe(
			'/details/tmdb/tv/1/title'
		);
	});
});
