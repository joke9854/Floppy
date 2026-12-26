import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { DiscoverCard, DiscoverScreen } from '#lib/discover/types.ts';
import Page from './+page.svelte';

// The screen reload after an action can take long (a rebuild): it never
// finishes here, so the page has to answer without it.
const { invalidate } = vi.hoisted(() => ({ invalidate: vi.fn(() => new Promise<void>(() => {})) }));
vi.mock('$app/navigation', () => ({ goto: vi.fn(), invalidate }));

const action = {
	candidate_media_type: 'movie',
	identity_media_type: 'movie',
	library_media_type: 'movie',
	source: 'tmdb',
	media_id: '1',
	season_number: '',
	active_media_type: 'movie',
	show_more: '0',
	row_key: 'trending',
	title: '',
	image: '',
	release_date: ''
};

function card(key: string, title: string): DiscoverCard {
	return {
		key,
		media_type: 'movie',
		title,
		href: `/details/${key}`,
		poster: '',
		poster_srcset: '',
		sub: 'Movie · 2026',
		lists_url: '',
		action: { ...action, title }
	};
}

const screen: DiscoverScreen = {
	media_type: 'movie',
	show_more: true,
	loading: false,
	options: [{ value: 'movie', label: 'Movies', primary: true }],
	hidden_count: 0,
	hidden_summary: '',
	hero: [],
	rows: [
		{
			key: 'trending',
			title: 'Trending Right Now',
			see_all: '/discover/movie/trending',
			square: false,
			empty_message: '',
			cards: [card('movie:1', 'First Film'), card('movie:2', 'Second Film')]
		}
	],
	hidden: [],
	action_url: '/discover/action',
	refresh_url: '/discover/refresh',
	hide_url: '/discover/toggle-hidden',
	status_url: '/cache/status'
};

describe('/next/discover actions', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('takes a card out at the press, and puts it back when it could not be saved', async () => {
		document.cookie = 'csrftoken=test';
		let answer = (_response: Response) => {};
		vi.stubGlobal(
			'fetch',
			vi.fn(() => new Promise<Response>((resolve) => (answer = resolve)))
		);
		render(Page, { props: { data: { screen }, params: {} } as never });

		await page.getByRole('button', { name: 'Hide from Discover: First Film' }).click();
		await expect.element(page.getByText('First Film', { exact: true })).not.toBeInTheDocument();

		answer(new Response('', { status: 500 }));
		await expect.element(page.getByText('First Film', { exact: true })).toBeVisible();
	});

	it('hides a card and shows the toast at once, and Undo brings it back, without waiting for the reload', async () => {
		document.cookie = 'csrftoken=test';
		const fetch = vi.fn(async (_url: string, init?: RequestInit) => {
			const undo = String(init?.body).includes('action=undo');
			return new Response(
				JSON.stringify(
					undo
						? { message: 'Discover action undone.' }
						: { message: 'Hidden "First Film" from Discover.', undo_token: 'tok' }
				)
			);
		});
		vi.stubGlobal('fetch', fetch);
		render(Page, { props: { data: { screen }, params: {} } as never });

		await page.getByRole('button', { name: 'Hide from Discover: First Film' }).click();

		await expect.element(page.getByText('Hidden "First Film" from Discover.')).toBeVisible();
		await expect.element(page.getByText('First Film', { exact: true })).not.toBeInTheDocument();
		await expect.element(page.getByText('Second Film')).toBeVisible();
		expect(invalidate).toHaveBeenCalledWith('floppy:discover');

		await page.getByRole('button', { name: 'Undo' }).click();

		await expect.element(page.getByText('Discover action undone.')).toBeVisible();
		await expect.element(page.getByText('First Film', { exact: true })).toBeVisible();
	});
});
