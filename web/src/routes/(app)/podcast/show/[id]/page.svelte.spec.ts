import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Page from './+page.svelte';

const screen = {
	show: {
		id: 12,
		uuid: '',
		source: 'pocketcasts',
		title: 'No Uuid Cast',
		author: 'Host',
		image: '',
		description: '',
		url: '',
		website_url: null
	},
	activity: null,
	tracker: null,
	genres: [],
	details: [],
	links: [],
	episodes: {
		episodes: [
			{
				id: 1,
				uuid: 'ep-1',
				title: 'Episode One',
				number: 1,
				published: null,
				duration: '30 min',
				website_url: null,
				play_count: 0,
				plays: []
			}
		],
		total: 21,
		has_more: true,
		next_page: 2
	}
};

describe('/next/podcast/show/<id> (P4-P7)', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('draws a show with no uuid, with no Track button, and reads more episodes by id', async () => {
		const fetch = vi.fn(
			async () => new Response(JSON.stringify({ episodes: [], total: 21, has_more: false, next_page: null }))
		);
		vi.stubGlobal('fetch', fetch);
		render(Page, { props: { data: { screen, byId: true }, params: { id: '12' }, form: null } as never });

		await expect.element(page.getByRole('heading', { name: 'No Uuid Cast', level: 1 })).toBeVisible();
		await expect.element(page.getByText('Episode One')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Track' })).not.toBeInTheDocument();
		await page.getByRole('button', { name: 'Show more episodes' }).click();

		await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
		expect((fetch.mock.calls[0] as unknown as [string])[0]).toBe('/api/v1/details/podcast/show/12/?episode_page=2');
	});
});
