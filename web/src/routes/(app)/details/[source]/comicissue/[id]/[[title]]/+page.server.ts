import { error, redirect } from '@sveltejs/kit';
import { issueApiPath, publicQuery, withQuery, type IssueScreen } from '#lib/details/api.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, url, params }) => {
	// A public list card's link reads the page's public view (P4-P8).
	const response = await fetch(
		`${url.origin}${withQuery(issueApiPath(params.source, params.id), publicQuery(url.searchParams))}`
	);
	if (response.status === 400) {
		redirect(
			307,
			`/details/${encodeURIComponent(params.source)}/comicissue/${encodeURIComponent(params.id)}/` +
				`${encodeURIComponent(params.title ?? 'title')}${url.search}`
		);
	}
	if (!response.ok) {
		error(response.status >= 500 ? 503 : response.status, 'This issue could not load.');
	}
	return { issue: (await response.json()) as IssueScreen };
};
