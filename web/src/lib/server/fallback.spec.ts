import { describe, expect, it } from 'vitest';
import { isHttpError, isRedirect } from '@sveltejs/kit';
import { ACTION_ROUTES, djangoAnswers, djangoPath, passesToDjango, webDrawsNotFound, type Arrival } from './fallback';

const page = (over: Partial<Arrival> = {}): Arrival => ({
	method: 'GET',
	routeId: '/(app)/settings/[page]',
	accept: 'text/html,application/xhtml+xml,*/*;q=0.8',
	search: new URLSearchParams(),
	isDataRequest: false,
	...over
});

describe('passesToDjango', () => {
	it('keeps a web page opened in the browser', () => {
		expect(passesToDjango(page())).toBe(false);
		expect(passesToDjango(page({ accept: '*/*' }))).toBe(false);
		expect(passesToDjango(page({ accept: null }))).toBe(false);
		expect(passesToDjango(page({ method: 'HEAD' }))).toBe(false);
	});

	it('sends what no web route answers to Django', () => {
		expect(passesToDjango(page({ routeId: null }))).toBe(true);
		expect(passesToDjango(page({ routeId: null, method: 'POST' }))).toBe(true);
	});

	it("sends a Django form posted at a page's address to Django", () => {
		for (const method of ['POST', 'PUT', 'PATCH', 'DELETE']) {
			expect(passesToDjango(page({ method }))).toBe(true);
		}
	});

	it("keeps the sign-in pages' own form actions", () => {
		for (const routeId of ACTION_ROUTES) {
			expect(passesToDjango(page({ routeId, method: 'POST' }))).toBe(false);
		}
	});

	it("sends a JSON read at a page's address to Django", () => {
		expect(passesToDjango(page({ accept: 'application/json' }))).toBe(true);
		expect(passesToDjango(page({ accept: 'application/json, text/plain, */*' }))).toBe(true);
		expect(passesToDjango(page({ accept: 'text/html, application/json' }))).toBe(false);
	});

	it("keeps SvelteKit's own data reads", () => {
		expect(passesToDjango(page({ isDataRequest: true, accept: 'application/json' }))).toBe(false);
	});

	it('sends Discover debug to Django', () => {
		const debug = page({ routeId: '/(app)/discover', search: new URLSearchParams('discover_debug=1') });
		expect(passesToDjango(debug)).toBe(true);
		expect(passesToDjango({ ...debug, search: new URLSearchParams('discover_debug=0') })).toBe(false);
	});
});

describe('ACTION_ROUTES', () => {
	it('lists every route with form actions', () => {
		const sources = import.meta.glob('/src/routes/**/+page.server.ts', {
			query: '?raw',
			import: 'default',
			eager: true
		}) as Record<string, string>;
		const withActions = Object.entries(sources)
			.filter(([, source]) => /export const actions\b/.test(source))
			.map(([file]) => file.replace('/src/routes', '').replace('/+page.server.ts', '') || '/');
		expect(new Set(withActions)).toEqual(ACTION_ROUTES);
	});
});

describe('djangoPath', () => {
	it('drops the web base and keeps the rest', () => {
		expect(djangoPath('/next/tv/5/episode-ordering/', '/next')).toBe('/tv/5/episode-ordering/');
		expect(djangoPath('/next', '/next')).toBe('/');
		expect(djangoPath('/settings/preferences', '')).toBe('/settings/preferences');
	});
});

describe('djangoAnswers', () => {
	const thrown = (call: () => never): unknown => {
		try {
			call();
		} catch (signal) {
			return signal;
		}
		throw new Error('djangoAnswers returned');
	};

	it('redirects to a Django address that is not this page', () => {
		const locals: App.Locals = { user: null };
		const signal = thrown(() =>
			djangoAnswers(
				locals,
				new URL('https://f.example/next/details/musicbrainz/music/1/x'),
				'/details/musicbrainz/music/1/x'
			)
		);
		expect(isRedirect(signal) && signal.location).toBe('/details/musicbrainz/music/1/x');
		expect(locals.djangoAnswers).toBeUndefined();
	});

	it("marks the request when Django's address is this page's own", () => {
		const locals: App.Locals = { user: null };
		const signal = thrown(() =>
			djangoAnswers(locals, new URL('https://f.example/settings/rss?a=1'), '/settings/rss?a=1', 302)
		);
		expect(isHttpError(signal, 409)).toBe(true);
		expect(locals.djangoAnswers).toBe(true);
	});
});

describe('webDrawsNotFound', () => {
	const HTML = 'text/html; charset=utf-8';
	const unknown = page({ routeId: null });

	it("draws the web's 404 for a page neither app has", () => {
		expect(webDrawsNotFound(unknown, 404, HTML)).toBe(true);
		expect(webDrawsNotFound(page({ routeId: null, method: 'HEAD' }), 404, HTML)).toBe(true);
	});

	it("keeps Django's answer otherwise", () => {
		expect(webDrawsNotFound(unknown, 200, HTML)).toBe(false);
		expect(webDrawsNotFound(unknown, 404, 'application/json')).toBe(false);
		expect(webDrawsNotFound(unknown, 404, null)).toBe(false);
		expect(webDrawsNotFound(page({ routeId: null, method: 'POST' }), 404, HTML)).toBe(false);
		// A Django-drawn page at a web route's address (djangoAnswers) is not this path.
		expect(webDrawsNotFound(page(), 404, HTML)).toBe(false);
	});
});
