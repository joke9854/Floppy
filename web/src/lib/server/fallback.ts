/**
 * The web's fallback to Django (v2 P5-C, docs/plans/p5-cutover.md). At the
 * root the two apps share paths, so the web's route table decides: a request
 * no web page answers goes on to Django unchanged.
 */
import { error, redirect } from '@sveltejs/kit';

/** The routes with SvelteKit form actions: the only ones that take a POST themselves. */
export const ACTION_ROUTES: ReadonlySet<string> = new Set(['/login', '/signup', '/recover']);

export interface Arrival {
	method: string;
	/** SvelteKit's route id, null when no web route matches. */
	routeId: string | null;
	accept: string | null;
	search: URLSearchParams;
	/** A SvelteKit `__data.json` read for a web page. */
	isDataRequest: boolean;
}

/** True when Django, not a web page, answers this request. */
export function passesToDjango(arrival: Arrival): boolean {
	if (arrival.routeId === null) return true;
	if (arrival.isDataRequest) return false;
	// Discover debug stays a Django page (p4-screens.md's kept list).
	if (arrival.search.get('discover_debug') === '1') return true;
	// A Django form or action posted at a page's address (Settings, setup,
	// episode ordering, match fix): web pages only answer GET.
	if (arrival.method !== 'GET' && arrival.method !== 'HEAD') return !ACTION_ROUTES.has(arrival.routeId);
	// A Django view read as JSON at a page's address; a browser asks for HTML.
	const accept = arrival.accept ?? '';
	return accept.includes('application/json') && !accept.includes('text/html');
}

/**
 * True when Django's answer to a page no web route has is its "Page Not
 * Found" page: the web draws its own 404 instead, so a mistyped address
 * looks like the rest of the app (Django's 404 is the old design).
 */
export function webDrawsNotFound(arrival: Arrival, status: number, contentType: string | null): boolean {
	if (status !== 404 || arrival.routeId !== null || arrival.isDataRequest) return false;
	if (arrival.method !== 'GET' && arrival.method !== 'HEAD') return false;
	return (contentType ?? '').includes('text/html');
}

/** The Django path for a web URL: the same path without the web's base. */
export function djangoPath(pathname: string, base: string): string {
	if (!base || !pathname.startsWith(base)) return pathname;
	return pathname.slice(base.length) || '/';
}

/**
 * Send the visitor to a page Django draws (a type or state the web has no
 * page for). Under `/next` that is a redirect to Django's address; at the
 * root Django's address is this page's own, so the redirect would loop: the
 * request is marked instead and the `handle` hook lets Django answer it (P5-D).
 */
export function djangoAnswers(locals: App.Locals, url: URL, target: string, status: 302 | 303 | 307 = 307): never {
	const goal = new URL(target, url.origin);
	if (goal.pathname === url.pathname && goal.search === url.search) {
		locals.djangoAnswers = true;
		error(409, 'Django answers this page.');
	}
	redirect(status, target);
}
