/**
 * The strings of the detail page's lazy dialogs (the sessions dialog, the
 * ratings graph) and the studio page (P4-L3b). Kept out of `strings.ts`, which
 * the detail page loads, so they cost nothing until opened.
 */
export const ls = {
	founded: (date: string) => `Founded ${date}`,
	website: 'Website',
	noTitles: 'No titles available.',
	activityHistory: 'Activity history',
	streaming: 'Streaming',
	rentOrBuy: 'Rent or buy',
	sessionsLoadFailed: 'The activity history could not load.',
	sessionsEmpty: 'No activity recorded.',
	sessionsCapped: (days: number) => `Showing the latest ${days} days.`,
	atAGlance: 'At a glance',
	editTracking: 'Edit tracking',
	viewSessions: 'View session history',
	ratingsGraph: 'Ratings graph',
	graphLoadFailed: 'The ratings graph could not load.',
	graphEmpty: 'No ratings stored yet.',
	graphKind: (kind: string) => (kind === 'trakt' ? 'Trakt ratings' : kind === 'imdb' ? 'IMDb ratings' : 'Ratings'),
	loading: 'Loading…',
	graphCell: (score: number, votes: number | null) =>
		votes === null ? `${score}` : `${score} · ${votes.toLocaleString('en-US')} ${votes === 1 ? 'vote' : 'votes'}`,
	watchedTimes: (count: number) => (count === 1 ? 'Watched' : `Watched · ${count}`),
	watchHistory: 'Watch history',
	deleteWatch: (when: string) => `Delete the watch of ${when}`,
	keepWatch: 'Keep',
	deleteWatchAsk: 'Delete this watch?',
	deleteLastWatchAsk: 'Delete this watch? It is the only one, so the movie leaves your library.',
	deleteWatchFailed: 'The watch could not be deleted.',
	castAndCrew: 'Cast & Crew',
	otherCrew: 'Other',
	loadingPeople: 'Loading the cast and crew',
	peopleFailed: 'The cast and crew could not load.',
	tryAgain: 'Try again',
	linksBy: 'Links and prices by Streaming Availability API (Movie of the Night)',
	leaving: (date: string) => `Leaving ${date}`
};
