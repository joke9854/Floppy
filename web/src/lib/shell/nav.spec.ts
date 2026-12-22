import { describe, expect, it } from 'vitest';
import {
	LIBRARY_MORE,
	PRIMARY,
	YOU,
	detailHref,
	isCurrentHref,
	inLibrary,
	libraryEntry,
	libraryHref,
	libraryItems,
	libraryTypeAt,
	reloadFor,
	sectionHref
} from './nav.ts';

describe('libraryItems', () => {
	it('keeps the order and names from the API and links each type to its Library', () => {
		const items = libraryItems([
			{ media_type: 'movie', label: 'Movies' },
			{ media_type: 'tv', label: 'TV Shows' },
			{ media_type: 'mystery', label: 'Mystery' }
		]);

		expect(items.map((item) => [item.label, item.href])).toEqual([
			['Movies', '/library/movie'],
			['TV Shows', '/library/tv'],
			['Mystery', '/medialist/mystery']
		]);
		expect(items.every((item) => item.icon)).toBe(true);
	});
});

describe('shell links', () => {
	it('point at the Django pages until their screens move to /next', () => {
		const hrefs = [...PRIMARY, ...LIBRARY_MORE, ...YOU].map((item) => item.href);

		expect(hrefs).toEqual([
			'/',
			'/discover',
			'/calendar',
			'/lists',
			'/collection',
			'/tags',
			'/create',
			'/history',
			'/statistics'
		]);
	});
});

describe('app links', () => {
	it('open the web Library for every Library type, Django for anything else', () => {
		expect(libraryHref('tv', '/next')).toBe('/next/library/tv');
		expect(libraryHref('music', '/next')).toBe('/next/library/music');
		expect(libraryHref('episode', '/next')).toBe('/medialist/episode');
	});

	it('navigate in place inside the app and reload into Django pages', () => {
		expect(reloadFor('/next/', '/next')).toBe('false');
		expect(reloadFor('/next/library/tv', '/next')).toBe('false');
		expect(reloadFor('/history', '/next')).toBe('');
		expect(reloadFor('/nextcloud', '/next')).toBe('');
	});

	it('mark the current screen, Home only at its root', () => {
		expect(isCurrentHref('/next/', '/next/', '/next')).toBe(true);
		expect(isCurrentHref('/next/', '/next/library/tv', '/next')).toBe(false);
		expect(isCurrentHref('/next/library/tv', '/next/library/tv', '/next')).toBe(true);
		expect(isCurrentHref('/next/library/tv', '/next/library/tvx', '/next')).toBe(false);
		expect(isCurrentHref('/history', '/history', '/next')).toBe(false);
	});
});

describe('detail links', () => {
	it('opens movie, show, episode and person pages on the web, everything else on Django', () => {
		expect(detailHref('/details/tmdb/movie/238/the-godfather', '/next')).toBe(
			'/next/details/tmdb/movie/238/the-godfather'
		);
		expect(detailHref('/details/openlibrary/book/OL1W/dune', '/next')).toBe('/next/details/openlibrary/book/OL1W/dune');
		expect(detailHref('/details/igdb/game/7/zelda', '/next')).toBe('/next/details/igdb/game/7/zelda');
		expect(detailHref('/details/comicvine/comic/4050-1/saga', '/next')).toBe(
			'/next/details/comicvine/comic/4050-1/saga'
		);
		// Anime opens the web page (P4-L3a), its episodes too; so does a comic issue, and its public view.
		expect(detailHref('/details/mal/anime/1/bebop', '/next')).toBe('/next/details/mal/anime/1/bebop');
		expect(detailHref('/details/tmdb/anime/1429/aot/season/1/episode/2', '/next')).toBe(
			'/next/details/tmdb/anime/1429/aot/season/1/episode/2'
		);
		expect(detailHref('/details/tmdb/movie/1/x/season/1/episode/2', '/next')).toBe(
			'/details/tmdb/movie/1/x/season/1/episode/2'
		);
		expect(detailHref('/details/comicvine/comicissue/4000-1/one', '/next')).toBe(
			'/next/details/comicvine/comicissue/4000-1/one'
		);
		expect(detailHref('/details/comicvine/comicissue/4000-1/one?public_view=1&public_list=7', '/next')).toBe(
			'/next/details/comicvine/comicissue/4000-1/one?public_view=1&public_list=7'
		);
		expect(detailHref('/details/tmdb/tv/1399/got?season=2', '/next')).toBe('/next/details/tmdb/tv/1399/got?season=2');
		// First-run setup's steps (P4-P6), and Import opened from it.
		for (const step of [
			'/setup/',
			'/setup/services/0/',
			'/setup/services/summary/',
			'/setup/connect/',
			'/setup/restart/'
		]) {
			expect(detailHref(step, '/next'), step).toBe(`/next${step}`);
		}
		expect(detailHref('/setup/connect/radarr/skip/', '/next')).toBe('/setup/connect/radarr/skip/');
		// A podcast show by id (P4-P7), not its Django actions.
		expect(detailHref('/podcast/show/12/', '/next')).toBe('/next/podcast/show/12/');
		expect(detailHref('/podcast/show/12/episodes/', '/next')).toBe('/podcast/show/12/episodes/');
		expect(detailHref('/settings/import?open=radarr&onboarding=1', '/next')).toBe(
			'/next/settings/import?open=radarr&onboarding=1'
		);
		expect(detailHref('/settings/account?x=1', '/next')).toBe('/settings/account?x=1');
		// A public list card's link (P4-P8); any other query stays on Django.
		expect(detailHref('/details/tmdb/movie/238/x?public_view=1&public_list=my-list', '/next')).toBe(
			'/next/details/tmdb/movie/238/x?public_view=1&public_list=my-list'
		);
		expect(detailHref('/details/tmdb/movie/238/x?public_view=1&public_list=7&edition_id=2', '/next')).toBe(
			'/details/tmdb/movie/238/x?public_view=1&public_list=7&edition_id=2'
		);
		expect(detailHref('/details/tmdb/tv/1399/got/season/1/episode/2', '/next')).toBe(
			'/next/details/tmdb/tv/1399/got/season/1/episode/2'
		);
		expect(detailHref('/details/music/artist/7/slowdive-7/', '/next')).toBe('/next/details/music/artist/7/slowdive-7/');
		expect(detailHref('/details/music/artist/7/slowdive-7/album/9/souvlaki-9/', '/next')).toBe(
			'/next/details/music/artist/7/slowdive-7/album/9/souvlaki-9/'
		);
		expect(detailHref('/details/music/album/9/releases', '/next')).toBe('/details/music/album/9/releases');
		expect(detailHref('/details/pocketcasts/podcast/abc-123/test-cast', '/next')).toBe(
			'/next/details/pocketcasts/podcast/abc-123/test-cast'
		);
		expect(detailHref('/details/gpodder/podcast/abc-123/', '/next')).toBe('/next/details/gpodder/podcast/abc-123/');
		expect(detailHref('/details/tmdb/podcast/abc-123/test-cast', '/next')).toBe(
			'/details/tmdb/podcast/abc-123/test-cast'
		);
		expect(detailHref('/person/tmdb/9273/amy-adams', '/next')).toBe('/next/person/tmdb/9273/amy-adams');
		expect(detailHref('/studio/igdb/1234/nintendo', '/next')).toBe('/next/studio/igdb/1234/nintendo');
		expect(detailHref('/studio/igdb/1234', '/next')).toBe('/studio/igdb/1234');
		expect(detailHref('/history?media_type=movie&media_id=238&source=tmdb', '/next')).toBe(
			'/next/history?media_type=movie&media_id=238&source=tmdb'
		);
		expect(detailHref('/history/sessions', '/next')).toBe('/history/sessions');
		expect(detailHref('/search?q=dune&media_type=movie', '/next')).toBe('/next/search?q=dune&media_type=movie');
		expect(detailHref('/search/id', '/next')).toBe('/search/id');
		expect(detailHref('/discover?media_type=movie', '/next')).toBe('/next/discover?media_type=movie');
		expect(detailHref('/discover/rows', '/next')).toBe('/discover/rows');
		expect(detailHref('/discover/movie/coming_soon', '/next')).toBe('/next/discover/movie/coming_soon');
		expect(detailHref('/statistics?start-date=all&end-date=all', '/next')).toBe(
			'/next/statistics?start-date=all&end-date=all'
		);
		expect(detailHref('/statistics/recap?month=2026-11', '/next')).toBe('/next/statistics/recap?month=2026-11');
		expect(detailHref('/statistics/recap', '/next')).toBe('/next/statistics/recap');
		expect(detailHref('/statistics/refresh', '/next')).toBe('/statistics/refresh');
		expect(detailHref('/lists?scope=shared', '/next')).toBe('/next/lists?scope=shared');
		expect(detailHref('/list/7', '/next')).toBe('/next/list/7');
		expect(detailHref('/list/my-list?sort=custom', '/next')).toBe('/next/list/my-list?sort=custom');
		expect(detailHref('/list/create', '/next')).toBe('/list/create');
		expect(detailHref('/list/7/add', '/next')).toBe('/next/list/7/add');
		expect(detailHref('/list/7/rss', '/next')).toBe('/list/7/rss');
		expect(detailHref('/tv/12/episode-ordering/', '/next')).toBe('/next/tv/12/episode-ordering/');
		expect(detailHref('/tv/12/', '/next')).toBe('/tv/12/');
		expect(detailHref('/matches/5/', '/next')).toBe('/next/matches/5/');
		expect(detailHref('/user/someone', '/next')).toBe('/next/user/someone');
		expect(detailHref('/matches/5/ignored/', '/next')).toBe('/matches/5/ignored/');
		expect(detailHref('/settings/notifications', '/next')).toBe('/next/settings/notifications');
		expect(detailHref('/settings/sidebar', '/next')).toBe('/next/settings/sidebar');
		expect(detailHref('/settings/preferences', '/next')).toBe('/next/settings/preferences');
		expect(detailHref('/settings/connected-apps', '/next')).toBe('/next/settings/connected-apps');
		expect(detailHref('/settings/integrations', '/next')).toBe('/next/settings/integrations');
		expect(detailHref('/settings/rss', '/next')).toBe('/next/settings/rss');
		expect(detailHref('/settings/import', '/next')).toBe('/next/settings/import');
		expect(detailHref('/details/tmdb/tv/1399/got/season/1', '/next')).toBe('/details/tmdb/tv/1399/got/season/1');
		expect(detailHref('/details/mal/anime/1/cowboy-bebop', '/next')).toBe('/next/details/mal/anime/1/cowboy-bebop');
		expect(detailHref('/details/tmdb/anime/1429/aot/season/1', '/next')).toBe('/details/tmdb/anime/1429/aot/season/1');
		expect(detailHref('/details/tmdb/movie/238/x?fragment=secondary', '/next')).toBe(
			'/details/tmdb/movie/238/x?fragment=secondary'
		);
	});
});

describe('list search pages', () => {
	it("open a list's Add New Item and Add Recommendation on the web", () => {
		expect(detailHref('/list/12/add', '/next')).toBe('/next/list/12/add');
		expect(detailHref('/list/12/recommend?q=dune&media_type=movie', '/next')).toBe(
			'/next/list/12/recommend?q=dune&media_type=movie'
		);
		expect(detailHref('/list/12/add/submit', '/next')).toBe('/list/12/add/submit');
	});
});

describe('sectionHref', () => {
	it('marks the Library of the title on screen, as the Django sidebar', () => {
		expect(sectionHref('/next/details/tmdb/movie/693134/dune-part-two', '/next')).toBe('/next/library/movie');
		expect(sectionHref('/next/details/tmdb/tv/1668/friends/season/1/episode/7', '/next')).toBe('/next/library/tv');
		expect(sectionHref('/next/details/mal/anime/1/x/season/1/episode/2', '/next')).toBe('/next/library/anime');
		expect(sectionHref('/next/details/music/artist/1/x/album/2/y', '/next')).toBe('/next/library/music');
		expect(sectionHref('/next/details/comicvine/comicissue/9/x', '/next')).toBe('/next/library/comic');
		expect(sectionHref('/next/library/movie', '/next')).toBeNull();
		expect(sectionHref('/next/person/tmdb/1/x', '/next')).toBeNull();
	});

	it('makes the Library link current on a type and on a title page, nowhere else', () => {
		expect(inLibrary('/next/library/anime', '/next')).toBe(true);
		expect(inLibrary('/next/details/tmdb/movie/1/x', '/next')).toBe(true);
		expect(inLibrary('/next/lists', '/next')).toBe(false);
		expect(inLibrary('/next/', '/next')).toBe(false);
	});

	it('makes the searched type Library current on Search', () => {
		expect(sectionHref('/next/search', '/next', { screen: { media_type: 'tv' } })).toBe('/next/library/tv');
		expect(sectionHref('/next/search/', '/next', { screen: { media_type: 'music' } })).toBe('/next/library/music');
		expect(sectionHref('/next/search', '/next', {})).toBeNull();
		expect(inLibrary('/next/search', '/next', { screen: { media_type: 'movie' } })).toBe(true);
	});
});

describe('libraryEntry', () => {
	const types = [
		{ media_type: 'tv', label: 'TV Shows' },
		{ media_type: 'movie', label: 'Movies' }
	];

	it('opens the type used last, else the first one', () => {
		expect(libraryEntry(types, 'movie')).toMatchObject({ label: 'Library', href: '/library/movie' });
		expect(libraryEntry(types)?.href).toBe('/library/tv');
		// A type turned off since, and TV Seasons, which folds into TV Shows.
		expect(libraryEntry(types, 'anime')?.href).toBe('/library/tv');
		expect(libraryEntry(types.toReversed(), 'season')?.href).toBe('/library/tv');
		expect(libraryEntry([], 'tv')).toBeNull();
	});

	it('reads the type from a Library path only', () => {
		expect(libraryTypeAt('/next/library/movie', '/next')).toBe('movie');
		expect(libraryTypeAt('/next/library/tv/', '/next')).toBe('tv');
		expect(libraryTypeAt('/next/lists', '/next')).toBeNull();
	});
});
