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

	it('sends anything else to the start page', () => {
		for (const next of [null, '', 'https://evil.example/', '//evil.example/next/', '/\evil', '/admin/', '/nextdoor']) {
			expect(safeNext(next, '/next')).toBe('/next/');
		}
	});
});
