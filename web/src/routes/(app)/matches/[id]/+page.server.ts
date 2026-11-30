import { error } from '@sveltejs/kit';
import type { MatchFixScreen } from '#lib/matchfix/form.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, params, url }) => {
	// The Django Fix match page's title and TMDB search (v2 P4-P2).
	const query = new URLSearchParams();
	const q = url.searchParams.get('q');
	if (q) query.set('q', q);
	const response = await fetch(`${url.origin}/api/v1/integrations/match-fix/${params.id}/screen/?${query}`);
	if (response.status === 404) error(404, 'This movie or show is not tracked.');
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'Fix match could not load.');
	return { screen: (await response.json()) as MatchFixScreen };
};
