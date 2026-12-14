import { describe, expect, it } from 'vitest';
import { isDjangoReturn } from './auth/returns';
import { safeNext } from './paths';

describe('safeNext', () => {
	it('keeps paths inside the app', () => {
		expect(safeNext('/next/library?page=2', '/next')).toBe('/next/library?page=2');
		expect(safeNext('/next', '/next')).toBe('/next');
	});

	it("keeps an app's OAuth pages, which Django draws", () => {
		const authorize = '/o/authorize/?client_id=abc&redirect_uri=cinetrack%3A%2F%2Foauth&state=x';
		expect(safeNext(authorize, '/next')).toBe(authorize);
		expect(safeNext('/o/device/', '/next')).toBe('/o/device/');
		expect(isDjangoReturn(authorize)).toBe(true);
		expect(isDjangoReturn('/next/library')).toBe(false);
		// Only those two: other OAuth endpoints and look-alikes still go home.
		for (const next of ['/o/token/', '/o/authorizex/', '/oauth/authorize/', '//o/authorize/']) {
			expect(safeNext(next, '/next')).toBe('/next/');
		}
	});

	it('keeps the other Django pages a sign-in returns to', () => {
		expect(safeNext('/accounts/3rdparty/', '/next')).toBe('/accounts/3rdparty/');
		expect(safeNext('/discover?discover_debug=1', '/next')).toBe('/discover?discover_debug=1');
		for (const next of [
			'/discover',
			'/discover?discover_debug=0',
			'/discoverx?discover_debug=1',
			'/accounts/logout/'
		]) {
			expect(isDjangoReturn(next)).toBe(false);
		}
	});

	it('keeps any local path at the root (P5-D), Django pages included', () => {
		expect(safeNext('/library/movie?page=2', '')).toBe('/library/movie?page=2');
		expect(safeNext('/medialist/episode', '')).toBe('/medialist/episode');
		for (const next of [null, '', 'https://evil.example/', '//evil.example/', '/\\evil']) {
			expect(safeNext(next, '')).toBe('/');
		}
	});

	it('sends anything else to the start page', () => {
		for (const next of [null, '', 'https://evil.example/', '//evil.example/next/', '/\evil', '/admin/', '/nextdoor']) {
			expect(safeNext(next, '/next')).toBe('/next/');
		}
	});
});
