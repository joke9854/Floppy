import { redirect } from '@sveltejs/kit';
import type { Actions } from './$types';

export const actions: Actions = {
	/** Only reached without the page's script: Django's recovery page takes over (nothing posted is read). */
	default: () => {
		redirect(303, '/accounts/password/recover/');
	}
};
