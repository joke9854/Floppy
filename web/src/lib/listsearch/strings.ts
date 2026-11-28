/** Add New Item and Add Recommendation's strings (P4-M3b/c), as the Django pages word them. */
export const ls = {
	pageTitle: (mode: 'add' | 'recommend', name: string) =>
		mode === 'add' ? `Add Item - ${name} - Floppy` : `Recommend Item - ${name} - Floppy`,
	back: (name: string) => `Back to ${name}`,
	title: (mode: 'add' | 'recommend') => (mode === 'add' ? 'Add a New Item' : 'Recommend an Item'),
	sub: (mode: 'add' | 'recommend', name: string) =>
		mode === 'add'
			? `Search for media to add directly to "${name}"`
			: `Search for media to recommend adding to "${name}"`,
	placeholder: (type: string) => `Search ${type.toLowerCase()}...`,
	mediaType: 'Media type',
	start: 'Search for media above to get started',
	noResults: (q: string) => `No results found for "${q}"`,
	tryAgain: 'Try a different search term',
	later: 'Please try again in a moment.',
	pageOf: (page: number, total: number) => `Showing page ${page} of ${total}`,
	details: (type: string) => `${type} Details`,
	loading: 'Loading…',
	previewFailed: 'Unable to load details right now. Please try again.',
	synopsis: 'Synopsis',
	readMore: 'Read more',
	showLess: 'Show less',
	detailsHeading: 'Details',
	studio: 'Studio:',
	alreadyInList: 'Already in this list',
	alreadyRecommended: 'Already recommended',
	waiting: 'Waiting for approval',
	note: 'Note (optional)',
	notePlaceholder: 'Why do you recommend this?',
	cancel: 'Cancel',
	close: 'Close',
	addToList: 'Add to List',
	recommend: 'Recommend',
	saving: 'Saving…',
	failed: 'Could not save. Try again.'
};
