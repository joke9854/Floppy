/** The profile page's strings (P4-P3), as the Django page words them (lists/user_profile.html). */
export const pf = {
	pageTitle: (username: string) => `${username} - Floppy`,
	publicLists: 'Public Lists',
	listCount: (count: number) => (count === 1 ? '1 list' : `${count} lists`),
	emptyTitle: 'No Public Lists',
	emptyBody: "This user hasn't shared any public lists yet."
};
