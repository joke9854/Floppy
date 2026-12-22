import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { DiscoverCard, DiscoverRowPage } from '#lib/discover/types.ts';
import Page from './+page.svelte';

vi.mock('$app/navigation', () => ({ afterNavigate: vi.fn(), goto: vi.fn(), invalidate: vi.fn() }));

function card(n: number): DiscoverCard {
	return {
		key: `movie:tmdb:${n}`,
		media_type: 'movie',
		title: `Film ${n}`,
		href: `/details/tmdb/movie/${n}/film`,
		poster: '',
		poster_srcset: '',
		sub: 'Movie · 2026',
		lists_url: '',
		action: {
			candidate_media_type: 'movie',
			identity_media_type: 'movie',
			library_media_type: 'movie',
			source: 'tmdb',
			media_id: String(n),
			season_number: '',
			active_media_type: 'movie',
			show_more: '0',
			row_key: 'coming_soon',
			title: `Film ${n}`,
			image: '',
			release_date: ''
		}
	};
}

function list(numbers: number[], cursor: string): DiscoverRowPage {
	return {
		key: 'coming_soon',
		title: 'Coming Soon',
		media_type: 'movie',
		media_type_label: 'Movies',
		square: false,
		cards: numbers.map(card),
		cursor,
		action_url: '/discover/action'
	};
}

function show(first: DiscoverRowPage) {
	// Only the page's own data; the layout's is not read here.
	return render(Page, { data: { list: first, mobileGrid: 'compact' } } as never);
}

describe('a Discover row’s See All page', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('loads page after page while the end is near, even after an empty one, and shows a title once', async () => {
		const pages: Record<string, DiscoverRowPage> = {
			'a.1': list([], 'a.2'),
			'a.2': list([2, 3], 'a.3'),
			'a.3': list([4], '')
		};
		const fetch = vi.fn(
			async (url: string) =>
				new Response(JSON.stringify(pages[new URL(url, location.origin).searchParams.get('cursor')!]))
		);
		vi.stubGlobal('fetch', fetch);
		const { container } = await show(list([1, 2], 'a.1'));

		await expect.element(page.getByText('Film 4')).toBeInTheDocument();
		expect([...container.querySelectorAll('.ct-poster-title')].map((node) => node.textContent)).toEqual([
			'Film 1',
			'Film 2',
			'Film 3',
			'Film 4'
		]);
		expect(fetch).toHaveBeenCalledTimes(3);
		expect(container.querySelector('.ct-library-more')).toBeNull();
	});

	it('says when more could not load, and keeps what it has', async () => {
		vi.stubGlobal('fetch', async () => new Response('', { status: 503 }));
		await show(list([1], 'a.1'));
		await expect.element(page.getByText('More could not load. Scroll to try again.')).toBeInTheDocument();
		await expect.element(page.getByText('Film 1')).toBeInTheDocument();
	});

	it('hides a title and brings it back with Undo', async () => {
		document.cookie = 'csrftoken=test';
		vi.stubGlobal('fetch', async (_url: string, init?: RequestInit) => {
			const undo = String(init?.body).includes('action=undo');
			return new Response(JSON.stringify(undo ? { message: 'Undone.' } : { message: 'Hidden.', undo_token: 'tok' }));
		});
		await show(list([1, 2], ''));
		await page.getByRole('button', { name: 'Hide from Discover: Film 1' }).click();
		await expect.element(page.getByText('Film 1')).not.toBeInTheDocument();
		await page.getByRole('button', { name: 'Undo' }).click();
		await expect.element(page.getByText('Film 1')).toBeInTheDocument();
	});
});
