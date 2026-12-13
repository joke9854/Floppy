import { redirect } from '@sveltejs/kit';
import { readSignInScreen } from '#lib/auth/screen.ts';
import { safeNext } from '#lib/paths.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ locals, url, fetch }) => {
	const next = safeNext(url.searchParams.get('next'));
	if (locals.user) redirect(303, next);
	return { next, screen: await readSignInScreen(fetch, url.origin) };
};

export const actions: Actions = {
	/**
	 * Only reached without the page's script: Django's sign-up page takes over
	 * (the password is not read), keeping where the sign-up started.
	 */
	default: ({ url }) => {
		const next = safeNext(url.searchParams.get('next'));
		redirect(303, `/accounts/signup/?next=${encodeURIComponent(next)}`);
	}
};
