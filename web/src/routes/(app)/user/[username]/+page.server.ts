import { error } from '@sveltejs/kit';
import type { components } from '#lib/api/client.ts';
import type { PageServerLoad } from './$types';

export type ProfileScreen = components['schemas']['ProfileScreen'];

export const load: PageServerLoad = async ({ fetch, params, url }) => {
	// The Django profile page's lists (v2 P4-P3); signed-out visitors see it too.
	const response = await fetch(`${url.origin}/api/v1/users/${encodeURIComponent(params.username)}/profile/screen/`);
	if (response.status === 404) error(404, 'No such user.');
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'The profile could not load.');
	return { screen: (await response.json()) as ProfileScreen };
};
