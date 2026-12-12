import { loadFailed } from '#lib/loadFailed.ts';
import { studioApiPath, type StudioScreen } from '#lib/details/api.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url, params }) => {
	const response = await fetch(`${url.origin}${studioApiPath(params.source, params.id)}`);
	if (!response.ok) {
		await loadFailed(response);
	}
	return { studio: (await response.json()) as StudioScreen };
};
