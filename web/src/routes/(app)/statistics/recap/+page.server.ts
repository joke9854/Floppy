import { error } from '@sveltejs/kit';
import type { RecapScreen } from '#lib/statistics/recap.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url }) => {
	// The Django Monthly recap page (v2 P4-O3), any month.
	const month = url.searchParams.get('month');
	const query = month ? `?${new URLSearchParams({ month })}` : '';
	const response = await fetch(`${url.origin}/api/v1/statistics/recap/screen/${query}`);
	if (!response.ok) error(response.status >= 500 ? 503 : response.status, 'The recap could not load.');
	return { screen: (await response.json()) as RecapScreen };
};
