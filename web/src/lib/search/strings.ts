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
	pageOf: (page: number, total: number) => `Page ${page} of ${total}`,
	count: (n: number) => `${n} ${n === 1 ? 'result' : 'results'}`,
	showingFirst: (n: number) => `· Showing first ${n}`,
	noResults: 'No results found',
	noMatches: (q: string) =>
		`We couldn't find any matches for "${q}". Try checking your spelling or using different keywords.`,
	startTitle: 'Search',
	startBody: 'Type a title and press Enter.'
};
