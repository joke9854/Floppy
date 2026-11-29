/** The Episode ordering page's strings (P4-P1), as the Django page words them. */
export const eo = {
	pageTitle: (title: string) => `Episode ordering - ${title}`,
	title: 'Episode ordering',
	currentOrder: 'Current order:',
	intro: 'Choose how this series is numbered in your library. Review your viewing history before applying a change.',
	preview: 'Preview',
	noOrders:
		'No episode orders are available. Configure a provider credential and a verified series provider identity in metadata settings.',
	previewEpisodes: (count: number) => `Preview episodes (${count})`,
	explain:
		'Select the destination episode for each viewing. Select multiple episodes for a split. A combined viewing uses the destination and metadata of the viewing selected below; select that viewing only when the records represent the same play.',
	viewing: (title: string, id: number) => `${title} — Viewing #${id}`,
	dates: 'Dates:',
	score: 'Score:',
	destination: 'Destination episodes (hold Ctrl or Command to select several)',
	combine: 'Combine with viewing and use its dates, score, notes and status',
	keepSeparate: 'Keep as a separate viewing',
	undated: 'undated',
	archive: 'Archive this viewing under the original order, excluding it from active progress',
	noHistory: 'There is no episode viewing history to reconcile.',
	apply: 'Apply episode ordering',
	cancel: 'Cancel',
	loading: 'Loading every season of this order from the provider…',
	applying: 'Applying the new order…',
	failed: 'Could not reach Floppy. Try again.'
};
