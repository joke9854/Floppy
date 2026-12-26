import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Page from './+page.svelte';

const { invalidate } = vi.hoisted(() => ({ invalidate: vi.fn() }));
vi.mock('$app/navigation', () => ({ goto: vi.fn(), invalidate, invalidateAll: vi.fn() }));

const POSTER = 'data:image/gif;base64,R0lGODlhAQABAAAAACw=';

const emptyHome = {
	refreshing: false,
	track_time: true,
	mobile_grid_layout: 'compact',
	progress_card_layout: 'title',
	summary: { catch_up: 0, catch_up_shows: 0, airing_count: 0 },
	in_progress: [],
	in_progress_kinds: [],
	airing: [],
	recent: [],
	coming_soon: [],
	statuses: ['Completed', 'In progress', 'Paused', 'Dropped', 'Planning'].map((value) => ({ value, label: value }))
};

const actions = (key: number, status: string | null) => ({
	status,
	status_url: '/media_status',
	status_fields: { media_type: 'movie', instance_id: String(key) },
	lists_url: `/lists_modal/${key}`
});

const recentCard = (key: number, title: string) => ({
	key,
	media_type: 'movie',
	title,
	url: `/details/${key}`,
	poster: POSTER,
	poster_srcset: '',
	landscape: POSTER as string | null,
	landscape_srcset: '',
	episode_label: null as string | null,
	episode_title: null as string | null,
	subtitle: 'Yesterday',
	status: 'Completed',
	actions: actions(key, 'Completed')
});

const progressCard = (key: number, kind: 'movie' | 'show', title: string) => ({
	key,
	kind,
	media_type: kind === 'movie' ? 'movie' : 'tv',
	title,
	url: `/details/${key}`,
	poster: POSTER,
	poster_srcset: '',
	backdrop: null,
	progress_percent: 40,
	episode: kind === 'show' ? { season_number: 2, episode_number: 5, title: 'The One', runtime_label: '46m' } : null,
	check:
		kind === 'show'
			? {
					source: 'tmdb',
					media_id: String(key),
					season_number: 2,
					episode_number: 5,
					library_media_type: 'tv'
				}
			: null,
	time_left: kind === 'show' ? '2h 18m' : null,
	episodes_left: kind === 'show' ? 3 : null,
	remaining_seconds: kind === 'movie' ? 5400 : null,
	remaining_label: kind === 'movie' ? '1h 30m' : null,
	is_rewatch: false,
	year: null
});

const release = (key: number, day: string, tag: 'premiere' | 'finale' | null) => ({
	key,
	title: `Show ${key}`,
	url: `/episode/${key}`,
	poster: POSTER,
	poster_srcset: '',
	day,
	is_today: false,
	time: '21:00',
	label: `S1 E${key}`,
	tag,
	actions: null as ReturnType<typeof actions> | null
});

const renderHome = (home: object, nowPlaying: object = { active: false }) =>
	render(Page, {
		props: { data: { home, nowPlaying, username: 'reader', library: [] } } as never
	});

describe('/next Home', () => {
	// First: the other tests leave a delayed refresh behind, which would count here.
	it('reads Home again while a saved copy is being rebuilt', async () => {
		vi.useFakeTimers();
		try {
			await renderHome({ ...emptyHome, refreshing: true });
			await vi.advanceTimersByTimeAsync(3100);
			expect(invalidate).toHaveBeenCalledExactlyOnceWith('floppy:home');
		} finally {
			vi.useRealTimers();
		}
	});

	it('shows the empty state when no section has entries', async () => {
		renderHome(emptyHome);

		await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent('Home');
		await expect.element(page.getByText('Nothing to show yet')).toBeVisible();
	});

	it('shows the header counts and every section with its cards', async () => {
		renderHome({
			summary: { catch_up: 4, catch_up_shows: 2, airing_count: 3 },
			in_progress: [progressCard(1, 'show', 'Friends'), progressCard(2, 'movie', 'Heat')],
			in_progress_kinds: ['movie', 'show'],
			airing: [release(9, '2026-11-18', null), release(10, '2026-11-19', 'finale')],
			recent: [recentCard(3, 'Alien')],
			coming_soon: [{ ...release(1, '2026-12-01', 'premiere'), actions: actions(1, null) }],
			statuses: emptyHome.statuses
		});

		await expect.element(page.getByText('4 episodes to catch up on across 2 shows')).toBeVisible();
		await expect.element(page.getByText('3 airing this week')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Mark Friends S2 E5 watched' })).toBeVisible();
		await expect.element(page.getByText('S2 E5')).toBeVisible();
		await expect.element(page.getByText('1h 30m left')).toBeVisible();
		await expect.element(page.getByRole('heading', { name: 'Airing This Week' })).toBeVisible();
		// Airing is drawn in both layouts (two and three columns); CSS shows one.
		await expect.element(page.getByText('Finale', { exact: true }).first()).toBeVisible();
		await expect.element(page.getByText('Yesterday')).toBeVisible();
		await expect.element(page.getByText('Tue 1 Dec')).toBeVisible();
		await expect.element(page.getByText('Premiere', { exact: true })).toBeVisible();
	});

	it('puts the times on the progress bar and reads them out in full', async () => {
		renderHome({ ...emptyHome, in_progress: [progressCard(1, 'show', 'Friends'), progressCard(2, 'movie', 'Heat')] });

		await expect.element(page.getByText('46m', { exact: true })).toBeVisible();
		await expect.element(page.getByText('3 left · 2h 18m')).toBeInTheDocument();
		await expect.element(page.getByText('Next episode: 46m.')).toBeInTheDocument();
		await expect.element(page.getByText('3 episodes left, 2h 18m in all')).toBeInTheDocument();
		await expect.element(page.getByText('1h 30m left')).toBeVisible();
	});

	it.each([
		['title', '.ct-progress-foot'],
		['picture', '.ct-progress-frame']
	])('puts the check where the user chose: %s', async (layout, place) => {
		renderHome({
			...emptyHome,
			progress_card_layout: layout,
			in_progress: [progressCard(1, 'show', 'Friends'), progressCard(2, 'movie', 'Heat')]
		});

		const check = page.getByRole('button', { name: 'Mark Friends S2 E5 watched' });
		await expect.element(check).toBeVisible();
		expect(check.element().closest(place)).not.toBeNull();
		expect(document.querySelectorAll('.ct-check')).toHaveLength(1);
	});

	it('shows Recently Watched as wide cards, with the poster when there is no wide picture', async () => {
		renderHome({
			...emptyHome,
			recent: [
				{
					...recentCard(3, 'Friends'),
					media_type: 'tv',
					episode_label: 'S1 E5',
					episode_title: 'The East German Laundry Detergent',
					status: 'In progress'
				},
				{ ...recentCard(4, 'Heat'), landscape: null }
			]
		});

		await expect
			.element(page.getByRole('link', { name: /S1 E5 · The East German Laundry Detergent · Yesterday/ }))
			.toBeVisible();
		const wide = page.getByRole('img', { name: 'Friends' }).element();
		const poster = page.getByRole('img', { name: 'Heat' }).element();
		expect(wide.closest('.is-landscape')).not.toBeNull();
		expect(wide.classList).not.toContain('is-poster');
		expect(poster.classList).toContain('is-poster');
		// A link reads its title, then its status.
		await expect.element(page.getByRole('link', { name: /Friends.*In progress/ })).toBeInTheDocument();
	});

	describe('poster card actions', () => {
		afterEach(() => vi.unstubAllGlobals());

		it('offer the status menu and custom lists over each poster', async () => {
			renderHome({
				...emptyHome,
				recent: [recentCard(3, 'Alien')],
				coming_soon: [{ ...release(1, '2026-12-01', 'premiere'), actions: actions(1, null) }]
			});

			await expect
				.element(page.getByRole('button', { name: 'Status: Completed. Change status: Alien' }))
				.toBeInTheDocument();
			await expect.element(page.getByRole('button', { name: 'Add to custom lists: Alien' })).toBeInTheDocument();
			await expect.element(page.getByRole('button', { name: 'Add to tracker: Show 1' })).toBeInTheDocument();
		});

		it('post the picked status with the card fields', async () => {
			document.cookie = 'csrftoken=test';
			const fetch = vi.fn(
				async (_url: string, _init?: RequestInit) =>
					new Response(JSON.stringify({ saved: true, message: 'Alien: Paused.' }), { status: 200 })
			);
			vi.stubGlobal('fetch', fetch);
			renderHome({ ...emptyHome, recent: [recentCard(3, 'Alien')] });

			await page.getByRole('button', { name: 'Status: Completed. Change status: Alien' }).click();
			await page.getByRole('menuitem', { name: 'Paused' }).click();

			await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
			const [url, init] = fetch.mock.calls[0];
			expect(url).toBe('/media_status');
			const body = new URLSearchParams(String(init?.body));
			expect(body.get('status')).toBe('Paused');
			expect(body.get('instance_id')).toBe('3');
			expect(body.get('media_type')).toBe('movie');
		});
	});

	it('filters In Progress by type', async () => {
		renderHome({
			...emptyHome,
			in_progress: [progressCard(1, 'show', 'Friends'), progressCard(2, 'movie', 'Heat')],
			in_progress_kinds: ['movie', 'show']
		});

		await page.getByRole('button', { name: 'Movies' }).click();

		await expect.element(page.getByRole('link', { name: 'Heat' })).toBeVisible();
		await expect.element(page.getByRole('link', { name: 'Friends' })).not.toBeInTheDocument();
	});

	it('shows Now Playing in the header with time left', async () => {
		renderHome(emptyHome, {
			active: true,
			title: 'Severance',
			episode_code: 'S2 E3',
			episode_title: 'Who Is Alive?',
			display_image: POSTER,
			status: 'paused',
			url: '/details/95396',
			offset_seconds: 1200,
			duration_seconds: 3000
		});

		const pill = page.getByRole('link', { name: 'Now Playing: Severance S2 E3' });
		await expect.element(pill).toBeVisible();
		await expect.element(page.getByText('Paused')).toBeVisible();
		await expect.element(page.getByText('30 min left')).toBeVisible();
		await expect.element(page.getByText('20:00 / 50:00')).toBeVisible();
	});
});
