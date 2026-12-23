import { page } from 'vitest/browser';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { SearchScreen } from '#lib/search/types.ts';
import Page from './+page.svelte';

const navigated = vi.hoisted(() => ({ run: null as null | ((navigation: { type: string }) => void) }));
vi.mock('$app/navigation', () => ({
	afterNavigate: (run: (navigation: { type: string }) => void) => (navigated.run = run),
	goto: vi.fn(),
	invalidateAll: vi.fn()
}));

const past = (id: number, query: string) => ({ id, query, media_type: 'movie', media_type_label: 'Movies' });

const screen = (overrides: Partial<SearchScreen> = {}): SearchScreen => ({
	query: '',
	media_type: 'movie',
	search_types: [{ value: 'movie', label: 'Movies' }],
	source: null,
	source_options: [],
	error: null,
	local: { total: 0, limit: 0, rows: [] },
	results: { page: 1, total_pages: 0, total_results: 0, pages: [], rows: [] },
	music: null,
	history: [past(1, 'Dune'), past(2, 'Alien')],
	...overrides
});

const show = (value: SearchScreen) => render(Page, { data: { screen: value } } as never);

describe('the Search page’s music cards', () => {
	it('show the status of what is in the library', async () => {
		const albums = [
			{ title: 'Kid A', subtitle: 'Radiohead', image: null, url: '/a/1', status: 'in-progress', score: null },
			{ title: 'Amnesiac', subtitle: 'Radiohead', image: null, url: '/a/2', status: null, score: null }
		];
		show(
			screen({
				query: 'radiohead',
				music: {
					local_artists: { total: 0, rows: [] },
					local_albums: { total: 2, rows: albums },
					online_artists: [],
					online_releases: [{ title: 'OK Computer', subtitle: '1997', image: null, url: '/a/3' }]
				} as never
			})
		);

		await expect.element(page.getByRole('link', { name: /In progress.*Kid A/ })).toBeVisible();
		// Untracked: room for a status in the library's row, none in the online results.
		expect(document.querySelectorAll('.ct-status')).toHaveLength(2);
		expect(document.querySelectorAll('.ct-status[data-status]')).toHaveLength(1);
	});
});

describe('the Search page’s history', () => {
	const fetched = vi.fn();
	let answer = [past(2, 'Alien')];

	beforeEach(() => {
		document.cookie = 'csrftoken=test';
		answer = [past(2, 'Alien')];
		vi.stubGlobal('fetch', async (path: string, init: RequestInit) => {
			fetched(init.method, path, init.body ? JSON.parse(String(init.body)) : undefined);
			return new Response(JSON.stringify({ history: answer }), { status: 200 });
		});
	});
	afterEach(() => {
		vi.unstubAllGlobals();
		fetched.mockClear();
	});

	it('lists past searches, takes one out and clears them all', async () => {
		show(screen());
		await expect
			.element(page.getByRole('link', { name: 'Dune Movies' }))
			.toHaveAttribute('href', '/search?q=Dune&media_type=movie');

		await page.getByRole('button', { name: 'Remove “Dune” from history' }).click();
		await expect.element(page.getByRole('link', { name: 'Dune Movies' })).not.toBeInTheDocument();
		expect(fetched).toHaveBeenLastCalledWith('DELETE', '/api/v1/search/history/1/', undefined);

		answer = [];
		await page.getByRole('button', { name: 'Clear all' }).click();
		await expect.element(page.getByText('Recent searches')).not.toBeInTheDocument();
		expect(fetched).toHaveBeenLastCalledWith('DELETE', '/api/v1/search/history/', undefined);
		await expect.element(page.getByText('Type a title and press Enter.')).toBeVisible();
	});

	it('records a search once its results are shown, but not when coming back to it', async () => {
		show(screen({ query: 'Dune' }));
		await expect.element(page.getByText('Recent searches')).not.toBeInTheDocument();
		navigated.run?.({ type: 'popstate' });
		expect(fetched).not.toHaveBeenCalled();
		navigated.run?.({ type: 'form' });
		await vi.waitFor(() =>
			expect(fetched).toHaveBeenCalledWith('POST', '/api/v1/search/history/', { query: 'Dune', media_type: 'movie' })
		);

		// Emptying the field brings the history back.
		await page.getByRole('searchbox').fill('');
		await expect.element(page.getByText('Recent searches')).toBeVisible();
	});
});
