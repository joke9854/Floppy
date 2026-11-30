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

		await expect.element(page.getByRole('heading', { level: 1 })).toHaveTextContent('Sign in');
		await expect.element(page.getByLabelText('Username')).toBeVisible();
		await expect.element(page.getByLabelText('Password')).toBeVisible();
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
		await page.getByLabelText('Password').fill('a-long-password-1');
		await page.getByRole('button', { name: 'Sign in' }).click();

		await expect.element(page.getByRole('alert')).toHaveTextContent('This account is inactive');
	});

	it('offers SSO providers, and only them when social-only', async () => {
		renderLogin({
			screen: screen({
				social_only: true,
				providers: [{ id: 'authelia', name: 'Authelia', login_url: '/accounts/oidc/authelia/login/?process=login' }]
			})
		});

		await expect.element(page.getByRole('button', { name: 'Continue with Authelia' })).toBeVisible();
		await expect.element(page.getByLabelText('Password')).not.toBeInTheDocument();
		const form = document.querySelector('form[data-sso]');
		expect(form?.getAttribute('action')).toBe('/accounts/oidc/authelia/login/?process=login&next=%2Fnext%2F');
	});
});
