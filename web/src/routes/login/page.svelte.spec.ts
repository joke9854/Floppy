import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Login from './+page.svelte';

const screen = (overrides: object = {}) => ({
	first_run: false,
	signup_open: false,
	social_only: false,
	redirect_to_sso: false,
	providers: [],
	posters: [],
	...overrides
});

const renderLogin = (data: object = {}) =>
	render(Login, {
		props: { data: { next: '/next/', screen: screen(), loggedOut: false, recovered: false, ...data } } as never
	});

describe('/next/login', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('asks for a username and password, with recovery on the web', async () => {
		renderLogin();

		await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent('Sign in to Floppy');
		await expect.element(page.getByLabelText('Username')).toBeVisible();
		await expect.element(page.getByLabelText('Password', { exact: true })).toBeVisible();
		await expect.element(page.getByRole('link', { name: 'Forgot password?' })).toHaveAttribute('href', '/recover');
		await expect.element(page.getByRole('link', { name: 'Register now' })).not.toBeInTheDocument();
	});

	it('welcomes the first account and links to sign-up (P4-P5)', async () => {
		renderLogin({ screen: screen({ first_run: true, signup_open: true }) });

		await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent('Welcome to Floppy');
		await expect
			.element(page.getByRole('link', { name: 'Create your account' }))
			.toHaveAttribute('href', '/signup?next=%2Fnext%2F');
	});

	it('says an inactive account is inactive, not a wrong password', async () => {
		vi.stubGlobal(
			'fetch',
			vi.fn(async () => new Response('{"status": 401}', { status: 401 }))
		);
		document.cookie = 'csrftoken=test-token';
		renderLogin();

		await page.getByLabelText('Username').fill('sleepy');
		await page.getByLabelText('Password', { exact: true }).fill('a-long-password-1');
		await page.getByRole('button', { name: 'Sign in' }).click();

		await expect.element(page.getByRole('alert')).toHaveTextContent('This account is inactive');
	});

	it('says sign-in is locked after too many tries, not that the password is wrong', async () => {
		let code = 'username_password_mismatch';
		vi.stubGlobal(
			'fetch',
			vi.fn(
				async () => new Response(JSON.stringify({ status: 400, errors: [{ code, message: 'x' }] }), { status: 400 })
			)
		);
		document.cookie = 'csrftoken=test-token';
		renderLogin();

		await page.getByLabelText('Username').fill('owner');
		await page.getByLabelText('Password', { exact: true }).fill('a-long-password-1');
		await page.getByRole('button', { name: 'Sign in' }).click();
		await expect.element(page.getByRole('alert')).toHaveTextContent('The username or password is not right.');

		code = 'too_many_login_attempts';
		await page.getByRole('button', { name: 'Sign in' }).click();
		await expect.element(page.getByRole('alert')).toHaveTextContent('Too many attempts.');
	});

	it('shows and hides the password', async () => {
		renderLogin();
		const password = page.getByLabelText('Password', { exact: true });

		await expect.element(password).toHaveAttribute('type', 'password');
		await page.getByRole('button', { name: 'Show password' }).click();
		await expect.element(password).toHaveAttribute('type', 'text');
		await page.getByRole('button', { name: 'Hide password' }).click();
		await expect.element(password).toHaveAttribute('type', 'password');
	});

	it('fills the wall with the posters and credits TMDB only for them', async () => {
		const { rerender } = renderLogin();
		await expect.element(page.getByText('Floppy · self-hosted media tracker')).toBeVisible();
		await expect.element(page.getByText('artwork from TMDB')).not.toBeInTheDocument();

		const posters = ['data:image/gif;base64,R0lGODlhAQABAAAAACw=', 'data:image/gif;base64,R0lGODlhAQABAAAAACw=#2'];
		await rerender({
			data: { next: '/next/', screen: screen({ posters }), loggedOut: false, recovered: false }
		} as never);
		await expect.element(page.getByText('artwork from TMDB')).toBeVisible();
		const tiles = [...document.querySelectorAll<HTMLElement>('.ct-entrance-wall span')];
		expect(tiles).toHaveLength(72);
		expect(tiles.every((tile) => tile.style.backgroundImage.startsWith('url('))).toBe(true);
	});

	it('offers SSO providers, and only them when social-only', async () => {
		renderLogin({
			screen: screen({
				social_only: true,
				providers: [{ id: 'authelia', name: 'Authelia', login_url: '/accounts/oidc/authelia/login/?process=login' }]
			})
		});

		await expect.element(page.getByRole('button', { name: 'Continue with Authelia' })).toBeVisible();
		await expect.element(page.getByLabelText('Password', { exact: true })).not.toBeInTheDocument();
		const form = document.querySelector('form[data-sso]');
		expect(form?.getAttribute('action')).toBe('/accounts/oidc/authelia/login/?process=login&next=%2Fnext%2F');
	});
});
