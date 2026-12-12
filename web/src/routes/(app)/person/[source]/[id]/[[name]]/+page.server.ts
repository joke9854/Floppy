import { redirect } from '@sveltejs/kit';
import { loadFailed } from '#lib/loadFailed.ts';
import { personApiPath, type PersonScreen } from '#lib/details/api.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url, params }) => {
	const response = await fetch(`${url.origin}${personApiPath(params.source, params.id)}`);
	if (response.status === 400) {
		// No person page for this source: the Django page says so.
		redirect(
			307,
			`/person/${encodeURIComponent(params.source)}/${encodeURIComponent(params.id)}/` +
				encodeURIComponent(params.name ?? 'person')
		);
	}
	if (!response.ok) {
		await loadFailed(response);
	}
	return { person: (await response.json()) as PersonScreen };
};
