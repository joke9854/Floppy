import { describe, expect, it } from 'vitest';
import { setupHref } from './href.ts';

describe('first-run setup links (P4-P6)', () => {
	it('opens Home and the steps on the web', () => {
		expect(setupHref('/', '/next')).toBe('/next/');
		expect(setupHref('/setup/', '/next')).toBe('/next/setup');
		expect(setupHref('/setup/services/1/', '/next')).toBe('/next/setup/services/1');
		expect(setupHref('/setup/import-status/', '/next')).toBe('/next/setup/import-status');
		expect(setupHref('/settings/import?open=radarr&onboarding=1', '/next')).toBe(
			'/next/settings/import?open=radarr&onboarding=1'
		);
	});

	it('keeps a Django-only path', () => {
		expect(setupHref('/accounts/login/', '/next')).toBe('/accounts/login/');
	});
});
