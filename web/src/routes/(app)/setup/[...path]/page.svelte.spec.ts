import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Setup from './+page.svelte';

const steps = [
	{ slug: 'media_types', label: 'Media Types', state: 'done' },
	{ slug: 'services', label: 'Services', state: 'active' },
	{ slug: 'services_summary', label: 'Summary', state: 'todo' }
];

const renderSetup = (screen: object) => render(Setup, { props: { data: { screen } } as never });

describe('/next/setup (P4-P6)', () => {
	afterEach(() => vi.unstubAllGlobals());

	it("asks which apps the user has for a media type and posts the picks to Django's step", async () => {
		document.cookie = 'csrftoken=test-token';
		const fetch = vi.fn(
			async () => new Response(JSON.stringify({ saved: true, location: '/setup/services/1/' }), { status: 200 })
		);
		vi.stubGlobal('fetch', fetch);
		renderSetup({
			step: 'services',
			redirect: '',
			steps,
			save_url: '/setup/services/0/',
			services: {
				media_type: 'movie',
				media_type_label: 'Movies',
				candidates: [
					{ slug: 'radarr', name: 'Radarr', setup_kind: 'host_url' },
					{ slug: 'trakt', name: 'Trakt', setup_kind: 'oauth' }
				],
				selected: ['trakt'],
				step_number: 1,
				step_total: 2,
				is_last_step: false
			}
		});

		await expect.element(page.getByRole('heading', { name: 'Do you use any of these apps for movies?' })).toBeVisible();
		await expect.element(page.getByText('Step 1 of 2')).toBeVisible();
		await expect.element(page.getByRole('checkbox', { name: 'Trakt' })).toBeChecked();
		await page.getByRole('checkbox', { name: 'Radarr' }).click();
		await page.getByRole('button', { name: 'Next' }).click();

		await vi.waitFor(() => expect(fetch).toHaveBeenCalled());
		const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
		expect(url).toBe('/setup/services/0/');
		expect(String(init.body)).toBe('sources=trakt&sources=radarr');
	});

	it('sends connecting to Settings > Import on the web, with Skip beside it', async () => {
		renderSetup({
			step: 'service_setup',
			redirect: '',
			steps,
			connect: {
				source: { slug: 'radarr', name: 'Radarr', setup_kind: 'host_url' },
				remaining_count: 2,
				import_url: '/settings/import?open=radarr&onboarding=1',
				skip_url: '/setup/connect/radarr/skip/'
			}
		});

		await expect.element(page.getByText('2 services left')).toBeVisible();
		await expect
			.element(page.getByRole('link', { name: 'Connect Radarr' }))
			.toHaveAttribute('href', '/settings/import?open=radarr&onboarding=1');
		await expect.element(page.getByRole('button', { name: 'Skip for now' })).toBeVisible();
	});

	it("shows each connected service's import", async () => {
		renderSetup({
			step: 'import_status',
			redirect: '',
			steps,
			save_url: '/setup/import-status/',
			imports: [{ slug: 'radarr', name: 'Radarr', setup_kind: 'host_url', state: 'done' }]
		});

		await expect.element(page.getByRole('heading', { name: 'You’re all set' })).toBeVisible();
		await expect.element(page.getByText('Done')).toBeVisible();
	});
});
