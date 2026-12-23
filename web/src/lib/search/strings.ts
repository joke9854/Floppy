/** Search's strings (P4-M1), as the Django page words them. */
export const sr = {
	title: 'Search',
	mediaType: 'Media type',
	source: 'Source',
	placeholder: (types: string) => `Search ${types}`,
	library: 'In Your Library',
	results: 'Results',
	moreResults: 'More Results',
	onlineResults: 'Online Results',
	artists: 'Artists',
	albums: 'Albums',
	add: 'Add',
	addLabel: (title: string) => `Add ${title}`,
	previous: 'Previous page',
	next: 'Next page',
	pages: 'Pages',
	pageOf: (page: number, total: number, results: number) =>
		results > 0 ? `Page ${page} of ${total} (${results} results)` : `Page ${page} of ${total}`,
	retry: 'Try again',
	count: (n: number) => `${n} ${n === 1 ? 'result' : 'results'}`,
	showingFirst: (n: number) => `· Showing first ${n}`,
	noResults: 'No results found',
	noMatches: (q: string) =>
		`We couldn't find any matches for "${q}". Try checking your spelling or using different keywords.`,
	startTitle: 'Search',
	startBody: 'Type a title and press Enter.',
	recent: 'Recent searches',
	clearAll: 'Clear all',
	removeSearch: 'Remove from history',
	removeSearchNamed: (q: string) => `Remove “${q}” from history`,
	historyFailed: 'Could not change the search history. Try again.'
};

/** The search palette's strings (P4-M2), as the Django palette words them. */
export const pl = {
	label: 'Command palette',
	placeholder: 'Search or jump to a page',
	results: 'Results',
	library: 'In your library',
	online: (q: string, types: string) => `Search online for “${q}” in ${types}`,
	empty: 'Nothing in your library or pages matches. Press Enter to search online.',
	failed: 'Could not load the results. Press Enter to search online.'
};
