// The OAuth pages an app (CineTrack) opens in a browser, which Django keeps
// drawing after the cutover: signing in on the way must come back to them.
// Its own module so only the sign-in pages load it, not every page with BASE.
const DJANGO_RETURNS = ['/o/authorize/', '/o/device/'];

/** True for a sign-in return that is a Django page (a full page load, not `goto`). */
export function isDjangoReturn(next: string): boolean {
	return DJANGO_RETURNS.some((path) => next.startsWith(path));
}
