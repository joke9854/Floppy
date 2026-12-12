/** Pages a signed-out visitor may open: sign in, sign up and password recovery (P4-P5). */
const PUBLIC_PATHS = new Set(['/login', '/signup', '/recover']);

/**
 * Pages Django also shows signed out (P4-P3, P4-P4, P4-P8): a user's profile,
 * a list's page (a public one; the page sends a visitor to sign in for any
 * other) and a title's page. Not the list's add, recommend or other pages.
 */
const PUBLIC_PAGES = [
	/^\/user\/[^/]+$/,
	/^\/list\/(?!(?:bulk-add|create|delete|edit|import-csv|share-view)$)[^/]+$/,
	// A title's page and a show's episode pages (P4-P8): Django's public view.
	// A comic issue too (its Django page is the same view).
	// Person and studio pages stay behind sign in, as on Django.
	/^\/details\/[^/]+\/(?:movie|tv|anime|manga|game|book|comic|comicissue|boardgame)\/[^/]+(?:\/[^/]+)?$/,
	/^\/details\/[^/]+\/(?:tv|anime)\/[^/]+\/[^/]+\/season\/\d+\/episode\/\d+$/
];

/** Whether a signed-out visitor may open `path` (BASE removed, no trailing slash). */
export function isPublicPath(path: string): boolean {
	return PUBLIC_PATHS.has(path) || PUBLIC_PAGES.some((pattern) => pattern.test(path));
}
