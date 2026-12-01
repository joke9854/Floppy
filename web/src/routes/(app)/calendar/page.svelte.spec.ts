import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import type { CalendarScreen } from '#lib/calendar/filter.ts';
import Page from './+page.svelte';

const statuses = [
	{ value: 'Completed', label: 'Completed' },
	{ value: 'In progress', label: 'In Progress' }
];

const screen = {
	user_id: 1,
	view: 'grid',
	year: 2026,
	month: 11,
	month_name: 'November',
	prev: { year: 2026, month: 10 },
	next: { year: 2026, month: 12 },
	today: { year: 2026, month: 12, day: 1 },
	selected_day: 1,
	weekdays: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
	weeks: [[0, 0, 0, 0, 0, 0, 1]],
	days: [],
	filter_types: [
		{ value: 'season', label: 'TV Season', in_month: true, statuses, month_statuses: ['Completed'] },
		{ value: 'tv', label: 'TV Show', in_month: false, statuses: [], month_statuses: [] }
	],
	reload_url: '/reload_calendar',
	export: {
		url: 'http://localhost/calendar/download/token',
		types: [
			{ value: 'tv', label: 'TV Shows', enabled: true },
			{ value: 'season', label: 'TV Seasons', enabled: true },
			{ value: 'movie', label: 'Movies', enabled: true }
		],
		statuses
	}
} as unknown as CalendarScreen;

describe('/next/calendar (design review)', () => {
	it('folds TV Seasons into the TV Shows export switch', async () => {
		render(Page, { props: { data: { screen }, params: {} } as never });

		await expect.element(page.getByRole('switch', { name: 'TV Shows' })).toBeChecked();
		await expect.element(page.getByRole('switch', { name: 'TV Seasons' })).not.toBeInTheDocument();
		const url = page.getByRole('textbox', { name: 'Calendar URL' }).element() as HTMLInputElement;
		expect(url.value).toContain('media_types=tv&media_types=movie');
		expect(url.value).not.toContain('media_types=season');
	});

	it("puts the status menu's back arrow in its header", async () => {
		render(Page, { props: { data: { screen }, params: {} } as never });

		await page.getByText('All Types').click();
		await page.getByRole('button', { name: 'TV Season Status' }).click();

		const back = page.getByRole('button', { name: 'Back to media types' });
		await expect.element(back).toBeVisible();
		expect(back.element().closest('.ct-cal-menu__head')).not.toBeNull();
		await back.click();
		await expect.element(page.getByRole('button', { name: 'TV Season Status' })).toBeVisible();
	});
});
