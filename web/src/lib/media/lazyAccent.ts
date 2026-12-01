/**
 * `use:lazyAccent={posterUrl}`: posterAccent.ts, fetched after first paint
 * (bundle budget). The colour is a finish, never needed before the page shows.
 */
export function lazyAccent(scope: HTMLElement, url: string | null | undefined) {
	let latest = url;
	let handle: { update: (url: string | null | undefined) => void } | null = null;
	let gone = false;
	import('./posterAccent.ts').then(({ posterAccent }) => {
		if (!gone) handle = posterAccent(scope, latest);
	});
	return {
		update(next: string | null | undefined) {
			latest = next;
			handle?.update(next);
		},
		destroy() {
			gone = true;
		}
	};
}
