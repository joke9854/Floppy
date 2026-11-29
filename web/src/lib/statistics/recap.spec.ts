import { describe, expect, it } from 'vitest';
import { entryMeta, rc } from './recap.ts';

describe('the recap', () => {
	it('notes a top entry by its episodes, else its time', () => {
		expect(entryMeta({ episodes: 1, duration: '45min' })).toBe('1 ep');
		expect(entryMeta({ episodes: 12, duration: '9h' })).toBe('12 eps');
		expect(entryMeta({ episodes: 0, duration: '2h 5min' })).toBe('2h 5min');
	});

	it('titles the page with the month', () => {
		expect(rc.pageTitle('November 2026')).toBe('November 2026 recap - Floppy');
	});
});
