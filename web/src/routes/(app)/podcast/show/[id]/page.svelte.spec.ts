import { page, userEvent } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Page from './+page.svelte';
await import('#lib/details/HeroActions.svelte');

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
	tracking: {
		status: null,
		status_url: '/trackers/podcast/12/status',
		status_fields: {},
		statuses: [{ value: 'Completed', label: 'Completed' }],
		score: null,
		score_url: null,
		scale_max: 10,
		lists_url: '/lists_modal/x',
		tags_url: '',
		sync_url: '/api/v1/sync/',
		sync_fields: {},
		collection: false,
		history_url: '/history?x=1',
		delete_plays: null
	},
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
				plays: [],
				lists_url: '',
				history: null
			}
		],
		total: 21,
		has_more: true,
		next_page: 2
	}
};

describe('/next/podcast/show/<id> (P4-P7)', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('draws a show with no uuid, with no Edit details, and reads more episodes by id', async () => {
		const fetch = vi.fn(
			async () => new Response(JSON.stringify({ episodes: [], total: 21, has_more: false, next_page: null }))
		);
		vi.stubGlobal('fetch', fetch);
		render(Page, { props: { data: { screen, byId: true }, params: { id: '12' }, form: null } as never });

		await expect.element(page.getByRole('heading', { name: 'No Uuid Cast', level: 1 })).toBeVisible();
		await expect.element(page.getByText('Episode One')).toBeVisible();
		// Its status changes by id; the track dialog needs a uuid.
		await page.getByRole('button', { name: 'Add to tracker' }).click();
		await expect.element(page.getByRole('menuitem', { name: 'Completed' })).toBeVisible();
		await expect.element(page.getByRole('menuitem', { name: 'Edit details' })).not.toBeInTheDocument();
		await userEvent.keyboard('{Escape}');
		await page.getByRole('button', { name: 'Show more episodes' }).click();

		await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
		expect((fetch.mock.calls[0] as unknown as [string])[0]).toBe('/api/v1/details/podcast/show/12/?episode_page=2');
	});
});
