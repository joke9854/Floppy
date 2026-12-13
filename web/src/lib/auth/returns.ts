// The Django pages a sign-in can come back to, which Django keeps drawing
// after the cutover (P5): an app's OAuth pages (CineTrack), the social
// account connections and Discover debug. Signing in on the way must come
// back to them with a full page load, not `goto`.
// Its own module so only the sign-in pages load it, not every page with BASE.
const DJANGO_RETURNS = ['/o/authorize/', '/o/device/', '/accounts/3rdparty/'];

/** True for a sign-in return that is a Django page (a full page load, not `goto`). */
export function isDjangoReturn(next: string): boolean {
	if (DJANGO_RETURNS.some((path) => next.startsWith(path))) return true;
	// Discover debug is Django's Discover page with ?discover_debug=1 (p4-screens.md's kept list).
	const [path, query = ''] = next.split('?', 2);
	return path === '/discover' && new URLSearchParams(query).get('discover_debug') === '1';
}
