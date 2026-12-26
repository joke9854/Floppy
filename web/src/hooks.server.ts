import { redirect } from '@sveltejs/kit';
import type { Handle, HandleFetch } from '@sveltejs/kit/hooks';
import { callDjango, djangoCall, visitorCall } from '#lib/server/django.ts';
import { djangoPath, passesToDjango, webDrawsNotFound } from '#lib/server/fallback.ts';
import { sessionUser } from '#lib/server/session.ts';
import { BASE } from '#lib/paths.ts';
import { isPublicPath } from '#lib/server/public.ts';

/** The visitor's address from nginx (X-Real-IP); empty when the header is missing. */
function clientAddress(event: { getClientAddress(): string }): string {
	try {
		return event.getClientAddress();
	} catch {
		return '';
	}
}

/** FLOPPY_DJANGO_FALLBACK (1, true, yes or on) turns the fallback to Django on. */
function fallbackOn(): boolean {
	return ['1', 'true', 'yes', 'on'].includes((process.env.FLOPPY_DJANGO_FALLBACK ?? '').toLowerCase());
}

function arrivalOf(event: Parameters<Handle>[0]['event']) {
	return {
		method: event.request.method,
		routeId: event.route.id,
		accept: event.request.headers.get('accept'),
		search: event.url.searchParams,
		isDataRequest: event.isDataRequest
	};
}

/**
 * Whether part of a page may stream in behind the rest (a details page's
 * sections). nginx holds a reply until it is whole or its buffers are full,
 * which made the page wait for the part meant to come later; the header this
 * decides tells nginx to pass each piece on as it comes.
 */
function streams(response: Response): boolean {
	return /^text\/(html|sveltekit-data)\b/.test(response.headers.get('content-type') ?? '');
}

/** Answer the visitor's request from Django, unchanged but for the web's base. */
function toDjango(event: Parameters<Handle>[0]['event']): Promise<Response> {
	const call = visitorCall(
		event.request,
		{ url: event.url, address: clientAddress(event), cookie: null },
		djangoPath(event.url.pathname, BASE) + event.url.search
	);
	return callDjango(call, event.request.body);
}

export const handle: Handle = async ({ event, resolve }) => {
	const path = event.url.pathname.slice(BASE.length).replace(/\/$/, '') || '/';
	if (path === '/health') return resolve(event);

	// P5-C: what no web page answers goes on to Django, before any sign-in
	// check (Django answers for its own views). Off until the cutover (P5-D).
	if (fallbackOn()) {
		const arrival = arrivalOf(event);
		if (passesToDjango(arrival)) {
			const answer = await toDjango(event);
			if (!webDrawsNotFound(arrival, answer.status, answer.headers.get('content-type'))) return answer;
			// Neither app has this page: the web's own 404 (the root error page).
			await answer.body?.cancel();
			return resolve(event);
		}
	}

	const isPublic = isPublicPath(path);
	try {
		event.locals.user = await sessionUser(event.fetch, event.url.origin);
	} catch (failure) {
		// The sign-in page still opens when Django is not answering.
		if (!isPublic) throw failure;
		event.locals.user = null;
	}

	if (!event.locals.user && !isPublic) {
		const next = encodeURIComponent(event.url.pathname + event.url.search);
		redirect(303, `${BASE}/login?next=${next}`);
	}

	const response = await resolve(event);
	// A page the web leaves to Django at its own address (djangoAnswers). An
	// in-app navigation gets this error, which the root error page answers
	// with a full page load; that comes here as a document request.
	if (event.locals.djangoAnswers) {
		if (event.isDataRequest) {
			return Response.json(
				{ message: 'Django answers this page.', django: true },
				{ status: 409, headers: { 'cache-control': 'no-store' } }
			);
		}
		return toDjango(event);
	}
	if (event.locals.user || isPublic) {
		// A signed-in page is the visitor's own: never kept by a shared cache
		// or shown again from the back/forward history after signing out. A
		// signed-out page neither: a list can turn private (Django's profile
		// is never_cache too).
		response.headers.set('cache-control', 'private, no-store');
	}
	if (streams(response)) response.headers.set('x-accel-buffering', 'no');
	return response;
};

export const handleFetch: HandleFetch = async ({ event, request, fetch }) => {
	const call = djangoCall(request, {
		url: event.url,
		address: clientAddress(event),
		cookie: event.request.headers.get('cookie'),
		language: event.request.headers.get('accept-language')
	});
	if (!call) return fetch(request);
	return callDjango(call, request.body);
};
