import { isDjangoReturn } from '#lib/auth/returns.ts';

/** The app's base path: empty, the site's root, since the cutover (P5-D). */
export const BASE: string = __FLOPPY_BASE__;

/**
 * Where to go after signing in: `next` when it is a path inside this app or
 * one of Django's OAuth pages (an app's sign-in), otherwise the app's start
 * page. Never another site, and never a protocol-relative (`//host`) or
 * backslash path a browser would treat as one.
 */
export function safeNext(next: string | null | undefined, base: string = BASE): string {
	const home = `${base}/`;
	if (!next || !next.startsWith('/') || next.startsWith('//') || next.includes('\\')) return home;
	if (isDjangoReturn(next)) return next;
	if (next !== base && !next.startsWith(`${base}/`)) return home;
	return next;
}
