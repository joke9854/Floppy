import { error, redirect } from '@sveltejs/kit';
import type { components } from '#lib/api/client.ts';
import { setupHref } from '#lib/setup/href.ts';
import type { PageServerLoad } from './$types';

export type SetupScreen = components['schemas']['SetupScreen'];

/** One step of the Django wizard (P4-P6); a step that moves on sends the visitor there. */
export const load: PageServerLoad = async ({ fetch, url, params }) => {
	const response = await fetch(`${url.origin}/api/v1/setup/screen/?path=${encodeURIComponent(params.path)}`);
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'Setup could not load.');
	const screen = (await response.json()) as SetupScreen;
	if (screen.redirect) redirect(303, setupHref(screen.redirect));
	return { screen };
};
