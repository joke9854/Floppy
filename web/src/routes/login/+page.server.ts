import { redirect } from '@sveltejs/kit';
import { readSignInScreen } from '#lib/auth/screen.ts';
import { safeNext } from '#lib/paths.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ locals, url, fetch }) => {
	const next = safeNext(url.searchParams.get('next'));
	if (locals.user) redirect(303, next);
	return {
		next,
		// First run, sign-up and SSO, as Django's login.html (P4-P5).
		screen: await readSignInScreen(fetch, url.origin),
		// After signing out, SSO does not sign straight back in (login.html's ?loggedout=1).
		loggedOut: url.searchParams.get('loggedout') === '1',
		recovered: url.searchParams.get('recovered') === '1'
	};
};

export const actions: Actions = {
	/**
	 * Only reached without the page's script (it signs in from the browser):
	 * the posted password is not read, and the Django sign-in page takes over.
	 */
	default: ({ url }) => {
		const next = safeNext(url.searchParams.get('next'));
		redirect(303, `/accounts/login/?next=${encodeURIComponent(next)}`);
	}
};
