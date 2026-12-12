/** The Fix match page's strings (P4-P2), as the Django page words them. */
export const mf = {
	pageTitle: 'Fix match - Floppy',
	back: 'Integrations',
	title: 'Fix match',
	intro: (mediaType: string, title: string) =>
		`Choose the correct TMDB ${mediaType === 'tv' ? 'show' : mediaType} for “${title}”. Your tracking data stays private to your account.`,
	searchLabel: 'Search titles',
	search: 'Search',
	preview: 'Preview',
	noResults: 'No supported TMDB results found.',
	review: 'Review changes',
	reviewNote: (title: string) =>
		`This will move the selected user-owned tracking data to ${title}. Provider identities and other users are not changed.`,
	plays: 'Movie plays / episode watches:',
	collections: 'Collection entries:',
	lists: 'List entries:',
	references: 'Saved source references:',
	mapping: 'Episode mapping (JSON; every listed source episode must remain mapped):',
	badMapping: 'The episode mapping must be a JSON object.',
	choose: 'Choose',
	useSource: 'Use source',
	useDestination: 'Use destination',
	note: 'Audit note (optional):',
	apply: 'Apply correction',
	cancel: 'Cancel',
	previewing: 'Asking TMDB for the title…',
	applying: 'Moving your tracking…',
	failed: 'Could not reach Floppy. Try again.'
};
