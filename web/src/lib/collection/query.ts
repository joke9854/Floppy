/** The Collection page's URL (P4-O2): the Django page's own query names. */
export const COLLECTION_PARAMS = [
	'q',
	'type',
	'format',
	'resolution',
	'hdr',
	'rating',
	'completeness',
	'sort',
	'direction',
	'layout'
] as const;
export const FILTER_PARAMS = ['type', 'format', 'resolution', 'hdr', 'rating', 'completeness'] as const;

export type CollectionParam = (typeof COLLECTION_PARAMS)[number];
export type CollectionChanges = Partial<Record<CollectionParam, string | null>>;

/**
 * The page's query string after `changes`: only its own names, without
 * empty values or `all` (no filter), in a fixed order; "" when none.
 */
export function collectionQuery(current: Pick<URLSearchParams, 'get'>, changes: CollectionChanges = {}): string {
	const query = new URLSearchParams();
	for (const name of COLLECTION_PARAMS) {
		const value = name in changes ? changes[name] : current.get(name);
		if (value && value !== 'all') query.set(name, value);
	}
	const text = query.toString();
	return text ? `?${text}` : '';
}

/** Clearing the filters keeps the search, sort and layout, as the page. */
export function clearFilters(): CollectionChanges {
	return Object.fromEntries(FILTER_PARAMS.map((name) => [name, null]));
}

/**
 * Picking a sort, as the page's `setSort`: the same one flips its
 * direction; another starts at its own (newest first for Date Collected).
 */
export function pickSort(sort: string, direction: string, next: string): { sort: string; direction: string } {
	if (next === sort) return { sort, direction: direction === 'asc' ? 'desc' : 'asc' };
	return { sort: next, direction: next === 'collected_at' ? 'desc' : 'asc' };
}
