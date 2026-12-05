import { page } from 'vitest/browser';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import Recover from './+page.svelte';

const renderRecover = () => render(Recover, { props: { data: { screen: null } } as never });

async function fillPasswords(second = 'a-new-long-password-2') {
	await page.getByLabelText('New password', { exact: true }).fill('a-new-long-password-2');
	await page.getByLabelText('Confirm new password', { exact: true }).fill(second);
	await page.getByRole('button', { name: 'Set new password' }).click();
}

describe('/next/recover', () => {
	afterEach(() => vi.unstubAllGlobals());

	it('asks for one code at a time, the authenticator first', async () => {
		renderRecover();

		await expect.element(page.getByLabelText('Authenticator code')).toBeVisible();
		await expect.element(page.getByLabelText('Recovery code')).not.toBeInTheDocument();

		await page.getByRole('button', { name: 'Use a recovery code' }).click();

		await expect.element(page.getByLabelText('Recovery code')).toHaveFocus();
		await expect.element(page.getByLabelText('Authenticator code')).not.toBeInTheDocument();
		await expect.element(page.getByText('Ask an admin to reset your password')).toBeVisible();
	});

	it('checks the two passwords before posting', async () => {
		const fetch = vi.fn();
		vi.stubGlobal('fetch', fetch);
		renderRecover();

		await page.getByLabelText('Username').fill('lost');
		await page.getByLabelText('Authenticator code').fill('123456');
		await fillPasswords('a-different-password-3');

		await expect.element(page.getByText('The two passwords are not the same.')).toBeVisible();
		expect(fetch).not.toHaveBeenCalled();
	});

	it('sends only the code on screen and shows the answer above the form', async () => {
		const fetch = vi.fn(
			async (_path: string, _init: RequestInit) =>
				new Response(JSON.stringify({ errors: { __all__: ['Unable to verify recovery details.'] } }), { status: 400 })
		);
		vi.stubGlobal('fetch', fetch);
		document.cookie = 'csrftoken=test-token';
		renderRecover();

		await page.getByLabelText('Username').fill('lost');
		await page.getByLabelText('Authenticator code').fill('123456');
		await page.getByRole('button', { name: 'Use a recovery code' }).click();
		await page.getByLabelText('Recovery code').fill('DEADBEEF');
		await fillPasswords();

		await expect.element(page.getByRole('alert')).toHaveTextContent('Unable to verify recovery details.');
		expect(JSON.parse(String(fetch.mock.calls[0][1].body))).toMatchObject({
			username: 'lost',
			recovery_code: 'DEADBEEF',
			authenticator_code: ''
		});
	});
});
