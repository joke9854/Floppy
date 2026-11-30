/** Pages a signed-out visitor may open: sign in. */
const PUBLIC_PATHS = new Set(['/login']);

/**
 * Pages Django also shows signed out (P4-P3, P4-P4): a user's profile and a
 * list's page (a public one; the page sends a visitor to sign in for any
 * other). Not the list's add, recommend or other pages.
 */
const PUBLIC_PAGES = [/^\/user\/[^/]+$/, /^\/list\/(?!(?:bulk-add|create|delete|edit|import-csv|share-view)$)[^/]+$/];

/** Whether a signed-out visitor may open `path` (BASE removed, no trailing slash). */
export function isPublicPath(path: string): boolean {
	return PUBLIC_PATHS.has(path) || PUBLIC_PAGES.some((pattern) => pattern.test(path));
}
