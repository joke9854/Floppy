import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Signup from './+page.svelte';

const screen = (overrides: object = {}) => ({
	first_run: true,
	signup_open: true,
	social_only: false,
	redirect_to_sso: false,
	providers: [],
	posters: [],
	...overrides
});

const renderSignup = (overrides: object = {}) =>
	render(Signup, { props: { data: { next: '/next/', screen: screen(overrides) } } as never });

describe('/next/signup (P4-P5)', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('says sign-up is closed when the server says so', async () => {
		renderSignup({ first_run: false, signup_open: false });

		await expect.element(page.getByRole('alert')).toHaveTextContent('Sign-up is closed');
		await expect.element(page.getByLabelText('Username')).not.toBeInTheDocument();
	});

	it('checks the two passwords before posting', async () => {
		const fetch = vi.fn();
		vi.stubGlobal('fetch', fetch);
		renderSignup();

		await page.getByLabelText('Username').fill('first');
		await page.getByLabelText('Password', { exact: true }).fill('a-long-password-1');
		await page.getByLabelText('Confirm password', { exact: true }).fill('a-long-password-2');
		await page.getByRole('button', { name: 'Create account', exact: true }).click();

		await expect.element(page.getByText('The two passwords are not the same.')).toBeVisible();
		expect(fetch).not.toHaveBeenCalled();
	});

	it('offers the sign-in services, and only them when social-only', async () => {
		const providers = [{ id: 'authelia', name: 'Authelia', login_url: '/accounts/oidc/authelia/login/' }];
		const { rerender } = renderSignup({ first_run: false, providers });
		await expect.element(page.getByRole('button', { name: 'Continue with Authelia' })).toBeVisible();
		await expect.element(page.getByLabelText('Username')).toBeVisible();

		await rerender({
			data: { next: '/next/', screen: screen({ first_run: false, social_only: true, providers }) }
		} as never);
		await expect.element(page.getByRole('button', { name: 'Continue with Authelia' })).toBeVisible();
		await expect.element(page.getByLabelText('Username')).not.toBeInTheDocument();
		await expect.element(page.getByRole('alert')).not.toBeInTheDocument();
	});

	it('greets the first account and warns about recovery', async () => {
		renderSignup();

		await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent('Welcome to Floppy');
		await expect.element(page.getByText('Set up an authenticator app right after signing up.')).toBeVisible();
		await expect.element(page.getByRole('button', { name: 'Create account + set up authenticator' })).toBeVisible();
	});

	it("shows allauth's field errors beside their fields", async () => {
		document.cookie = 'csrftoken=test-token';
		vi.stubGlobal(
			'fetch',
			vi.fn(
				async () =>
					new Response(
						JSON.stringify({
							status: 400,
							errors: [
								{ param: 'username', code: 'username_taken', message: 'A user with that username already exists.' }
							]
						}),
						{ status: 400 }
					)
			)
		);
		renderSignup();

		await page.getByLabelText('Username').fill('taken');
		await page.getByLabelText('Password', { exact: true }).fill('a-long-password-1');
		await page.getByLabelText('Confirm password', { exact: true }).fill('a-long-password-1');
		await page.getByRole('button', { name: 'Create account', exact: true }).click();

		await expect.element(page.getByText('A user with that username already exists.')).toBeVisible();
	});
});
