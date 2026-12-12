import { page } from 'vitest/browser';
import { describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import { openActivity, openCollection, openTrack } from '#lib/track/open.svelte.ts';
import Page from './+page.svelte';

vi.mock('#lib/track/open.svelte.ts', () => ({
	openTrack: vi.fn(),
	openActivity: vi.fn(),
	openCollection: vi.fn(),
	preloadTrack: vi.fn()
}));

const COVER = 'data:image/gif;base64,R0lGODlhAQABAAAAACw=';

const tracking = (overrides: object = {}) => ({
	status: null,
	status_url: '/media_save',
	status_fields: {},
	statuses: [],
	score: null,
	score_url: null,
	scale_max: 10,
	lists_url: '/lists_modal/comicissue/comicvine/342434',
	tags_url: '',
	sync_url: '',
	sync_fields: {},
	collection: true,
	history_url: '',
	delete_plays: null,
	...overrides
});

const issue = (overrides: object = {}) => ({
	media_type: 'comicissue',
	source: 'comicvine',
	media_id: '342434',
	title: 'The Song of Roland #1: TPB',
	volume_name: 'The Song of Roland',
	volume_url: '/details/comicvine/comic/49901/the-song-of-roland',
	issue_number: '1',
	cover_date: '2012-06-01',
	cover: COVER,
	synopsis: 'Roland holds the pass.',
	read: false,
	read_count: 0,
	tracking: tracking(),
	sections: ['details', 'authors', 'collection'],
	info: [
		{ label: 'Issue number', value: '1' },
		{ label: 'Volume name', value: 'The Song of Roland' },
		{ label: 'Cover date', value: '2012-06-01' }
	],
	authors: [],
	collection: { stats: [], entries: [] },
	public: false,
	...overrides
});

const show = (overrides: object = {}) =>
	render(Page, { props: { data: { issue: issue(overrides), username: 'reader', library: [] } } as never });

describe('comic issue page', () => {
	it('shows the volume, number, date and synopsis, and opens the dialogs', async () => {
		show();

		const title = page.getByRole('heading', { level: 1 }).getByRole('link', { name: 'The Song of Roland' });
		await expect.element(title).toHaveAttribute('href', '/details/comicvine/comic/49901/the-song-of-roland');
		await expect.element(page.getByText('Issue #1')).toBeVisible();
		await expect.element(page.getByText('Roland holds the pass.')).toBeVisible();
		await expect.element(page.getByText('Information')).toBeVisible();
		await expect.element(page.getByText('No collection data available')).toBeVisible();

		const target = { mediaType: 'comicissue', source: 'comicvine', mediaId: '342434' };
		await page.getByRole('button', { name: 'Mark Read' }).click();
		expect(openTrack).toHaveBeenCalledWith(target);
		await page.getByRole('button', { name: 'View your activity history' }).click();
		expect(openActivity).toHaveBeenCalledWith(target);
		await page.getByRole('button', { name: 'Add collection data' }).click();
		expect(openCollection).toHaveBeenCalledWith(target);
	});

	it('says Read and how many times once tracked, with the rating', async () => {
		show({
			read: true,
			read_count: 2,
			tracking: tracking({ score: 8, score_url: '/update-score/comicissue/1?media_id=342434&source=comicvine' })
		});

		await expect.element(page.getByRole('button', { name: 'Read', exact: true })).toBeVisible();
		await expect.element(page.getByText('Read 2 times')).toBeVisible();
		await expect.element(page.getByText('Edit rating')).toBeInTheDocument();
	});

	it('has no actions on a public view, and follows the layout order', async () => {
		show({ public: true, tracking: null, collection: null, sections: ['collection', 'details'] });

		await expect.element(page.getByText('Issue #1')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Mark Read' })).not.toBeInTheDocument();
		await expect.element(page.getByRole('button', { name: 'View your activity history' })).not.toBeInTheDocument();
		await expect.element(page.getByText('Collection')).not.toBeInTheDocument();
		await expect.element(page.getByText('Information')).toBeVisible();
	});
});
