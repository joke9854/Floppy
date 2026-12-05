import { redirect } from '@sveltejs/kit';
import { readSignInScreen } from '#lib/auth/screen.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ url, fetch }) => ({
	// For the poster wall.
	screen: await readSignInScreen(fetch, url.origin)
});

export const actions: Actions = {
	/** Only reached without the page's script: Django's recovery page takes over (nothing posted is read). */
	default: () => {
		redirect(303, '/accounts/password/recover/');
	}
};
