import { describe, expect, it } from 'vitest';
import { clearFilters, collectionQuery, pickSort } from './query.ts';

describe('the collection query', () => {
	it('keeps only the page names, without empty values or all', () => {
		const current = new URLSearchParams('type=movie&format=all&q=&page=3&other=1&sort=title');
		expect(collectionQuery(current)).toBe('?type=movie&sort=title');
	});

	it('applies changes and clears the filters but not the search or sort', () => {
		const current = new URLSearchParams('q=matrix&type=movie&hdr=HDR10&sort=title&direction=desc&layout=table');
		expect(collectionQuery(current, { resolution: '4k' })).toBe(
			'?q=matrix&type=movie&resolution=4k&hdr=HDR10&sort=title&direction=desc&layout=table'
		);
		expect(collectionQuery(current, clearFilters())).toBe('?q=matrix&sort=title&direction=desc&layout=table');
		expect(collectionQuery(new URLSearchParams(), { type: 'all' })).toBe('');
	});
});

describe('picking a sort', () => {
	it('flips the direction of the same sort', () => {
		expect(pickSort('title', 'asc', 'title')).toEqual({
			sort: 'title',
			direction: 'desc'
		});
		expect(pickSort('collected_at', 'desc', 'collected_at')).toEqual({
			sort: 'collected_at',
			direction: 'asc'
		});
	});

	it('starts another sort at its own direction', () => {
		expect(pickSort('title', 'desc', 'collected_at')).toEqual({
			sort: 'collected_at',
			direction: 'desc'
		});
		expect(pickSort('collected_at', 'desc', 'release_date')).toEqual({
			sort: 'release_date',
			direction: 'asc'
		});
	});
});
