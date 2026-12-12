import { describe, expect, it } from 'vitest';
import { isPublicPath } from './public.ts';

describe('signed-out pages', () => {
	it('opens sign in, a profile and a list page', () => {
		expect(isPublicPath('/login')).toBe(true);
		expect(isPublicPath('/signup')).toBe(true);
		expect(isPublicPath('/recover')).toBe(true);
		expect(isPublicPath('/user/someone')).toBe(true);
		expect(isPublicPath('/list/7')).toBe(true);
		expect(isPublicPath('/list/my-list')).toBe(true);
	});

	it("opens a title's page and a show's episodes (P4-P8)", () => {
		for (const path of [
			'/details/tmdb/movie/238/the-godfather',
			'/details/tmdb/movie/238',
			'/details/openlibrary/book/OL1W/dune',
			'/details/comicvine/comicissue/342434/tpb',
			'/details/tmdb/tv/1399/got/season/1/episode/2',
			'/details/mal/anime/1/bebop/season/1/episode/2'
		]) {
			expect(isPublicPath(path), path).toBe(true);
		}
	});

	it("keeps everything else behind sign in, a list's other pages too", () => {
		for (const path of [
			'/',
			'/lists',
			'/list/7/add',
			'/list/7/recommend',
			'/list/create',
			'/list/edit',
			'/user',
			'/user/a/b',
			'/person/tmdb/1/al-pacino',
			'/studio/tmdb/1/a24',
			'/details/music/artist/1/x',
			'/details/tmdb/movie/238/x/edit',
			'/details/sync/tmdb/movie/238'
		]) {
			expect(isPublicPath(path), path).toBe(false);
		}
	});
});
