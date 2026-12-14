import { error, redirect } from '@sveltejs/kit';
import type { components } from '#lib/api/client.ts';
import { BASE } from '#lib/paths.ts';
import { djangoAnswers } from '#lib/server/fallback.ts';
import type { PageServerLoad } from './$types';

export type ListPage = components['schemas']['ListPage'];

export const load: PageServerLoad = async ({ fetch, url, params, depends, locals }) => {
	depends('floppy:list');
	// One call: the Django list page's own context (v2 P4-I2, smart lists I3). Lists the web
	// does not draw (missing) open their Django page; others' public lists are view-only (O4b),
	// signed out too (P4-P4).
	const response = await fetch(`${url.origin}/api/v1/lists/page/${encodeURIComponent(params.ref)}/${url.search}`);
	// Signed out, a private list and a missing one answer alike: sign in (as
	// before P4-P4, when every signed-out visitor was sent there), so the
	// owner signed out on another device still gets to their list.
	if (response.status === 404 && !locals.user) {
		redirect(303, `${BASE}/login?next=${encodeURIComponent(url.pathname + url.search)}`);
	}
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'The list could not load.');
	const page = (await response.json()) as ListPage;
	if (!page.handled) djangoAnswers(locals, url, page.django_url + url.search, 302);
	return { page };
};
