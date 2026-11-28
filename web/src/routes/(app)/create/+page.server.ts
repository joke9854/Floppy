import { error } from '@sveltejs/kit';
import type { CreateScreen } from '#lib/create/form.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
	// The Django Create Custom Entry page's choices (v2 P4-M3a).
	const response = await fetch(`${url.origin}/api/v1/create/screen/`);
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'Create could not load.');
	return { screen: (await response.json()) as CreateScreen };
};
