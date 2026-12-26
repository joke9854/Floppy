import { page } from 'vitest/browser';
import { afterEach, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Page from './+page.svelte';

const { invalidate } = vi.hoisted(() => ({ invalidate: vi.fn(() => new Promise<void>(() => {})) }));
vi.mock('$app/navigation', () => ({ goto: vi.fn(), invalidate, replaceState: vi.fn() }));
vi.mock('$app/state', () => ({
	page: { params: { ref: '1' }, url: new URL('http://localhost/list/1?sort=custom'), state: {} }
}));

function card(key: number, title: string) {
	return {
		key,
		media_type: 'movie',
		title,
		url: `/details/tmdb/movie/${key}/x`,
		poster: '',
		poster_srcset: '',
		status: null,
		progress: null,
		subtitle: '',
		detail: '',
		repeats: null,
		shape: 'poster',
		rating: '',
		history_url: '',
		next_episode_url: '',
		cells: [],
		track: null
	};
}

const screen = {
	handled: true,
	list: { id: 1, name: 'Mine', description: '', tags: [], collaborators: [], links: [], breakdown: [] },
	urls: { reorder: '/list/1/reorder', edit: '', delete: '', edit_form: '/list/1/edit-form', url_template: '' },
	sorts: [{ value: 'custom', label: 'Custom' }],
	sort: 'custom',
	direction: 'desc',
	layout: 'grid',
	ordering: true,
	page: 1,
	has_next: false,
	total: 3,
	cards: [card(1, 'Alpha'), card(2, 'Beta'), card(3, 'Gamma')]
};

afterEach(() => vi.unstubAllGlobals());

const order = () =>
	[...document.querySelectorAll('.ct-list-page__cell')].map((cell) => cell.textContent!.match(/Alpha|Beta|Gamma/)![0]);

it('moves an item at the press, and saves quick presses one after another', async () => {
	document.cookie = 'csrftoken=test';
	const answers: ((response: Response) => void)[] = [];
	const fetch = vi.fn(() => new Promise<Response>((resolve) => answers.push(resolve)));
	vi.stubGlobal('fetch', fetch);
	render(Page, { props: { data: { page: screen, username: 'me', mobileGrid: 'comfortable' }, params: {} } as never });

	await page.getByText('Custom', { exact: false }).first().click();
	await page.getByRole('button', { name: 'Edit Item Order' }).click();
	await expect.element(page.getByRole('button', { name: 'Move next' }).first()).toBeVisible();

	await page.getByRole('button', { name: 'Move next' }).first().click();
	expect(order()).toEqual(['Beta', 'Alpha', 'Gamma']);
	await page.getByRole('button', { name: 'Move next' }).nth(1).click();
	expect(order()).toEqual(['Beta', 'Gamma', 'Alpha']);

	expect(fetch).toHaveBeenCalledTimes(1);
	answers[0](new Response(null, { status: 204 }));
	await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
	expect(invalidate).not.toHaveBeenCalled();
	answers[1](new Response(null, { status: 204 }));
	await vi.waitFor(() => expect(invalidate).toHaveBeenCalledWith('floppy:list'));
	expect(order()).toEqual(['Beta', 'Gamma', 'Alpha']);
});
