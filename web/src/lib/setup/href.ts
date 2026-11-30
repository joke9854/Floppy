import { BASE } from '#lib/paths.ts';
import { detailHref } from '#lib/shell/nav.ts';

/**
 * Where a wizard answer's Django path opens (P4-P6): Home and the setup steps
 * on the web, without Django's trailing slash; anything else as given.
 */
export function setupHref(location: string, base: string = BASE): string {
	const path = location.split('#')[0];
	if (path === '/' || path === '') return `${base}/`;
	const web = detailHref(path, base);
	if (web === path) return path;
	return web.length > base.length + 1 && web.endsWith('/') ? web.slice(0, -1) : web;
}
