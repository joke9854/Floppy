/** The Tags page's strings (P4-O1), as the Django page words them. */
export const tg = {
	pageTitle: 'Tags - Floppy',
	title: 'Tags',
	sub: "All tags you've created, with how many items use each one",
	sortBy: 'Sort tags',
	byName: 'Name',
	byCount: 'Most used',
	items: (count: number) => `${count} ${count === 1 ? 'item' : 'items'}`,
	empty: 'No tags yet. Add tags to items from their detail page to see them here.',
	deleteLabel: (name: string) => `Delete ${name} tag`,
	deleteTitle: 'Delete tag',
	confirm: (name: string) => `Delete the "${name}" tag from your library? This removes it from every item.`,
	cancel: 'Cancel',
	delete: 'Delete',
	deleting: 'Deleting…',
	deleted: (name: string) => `Deleted the "${name}" tag.`,
	failed: 'Could not delete the tag. Try again.'
} as const;
