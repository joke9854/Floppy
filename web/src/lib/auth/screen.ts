import type { components } from '#lib/api/client.ts';

export type SignInScreen = components['schemas']['SignInScreen'];
export type SignInProvider = components['schemas']['SignInProvider'];

/**
 * The sign-in page's switches (P4-P5): first run, sign-up, SSO. null when
 * Django does not answer; the pages then offer the password form alone.
 */
export async function readSignInScreen(fetch: typeof globalThis.fetch, origin: string): Promise<SignInScreen | null> {
	try {
		const response = await fetch(`${origin}/api/v1/auth/sign-in/screen/`);
		return response.ok ? ((await response.json()) as SignInScreen) : null;
	} catch {
		return null;
	}
}

/** A provider's Django sign-in, coming back to `next` (a web path) afterwards. */
export function providerAction(provider: SignInProvider, next: string): string {
	const join = provider.login_url.includes('?') ? '&' : '?';
	return `${provider.login_url}${join}next=${encodeURIComponent(next)}`;
}

/** allauth headless's field errors (`errors[].param`), by field; `''` for the form as a whole. */
export function headlessErrors(body: unknown): Record<string, string> {
	const errors: Record<string, string> = {};
	const list = (body as { errors?: { param?: string; message?: string }[] } | null)?.errors ?? [];
	for (const error of list) {
		const key = error.param ?? '';
		if (error.message && !errors[key]) errors[key] = error.message;
	}
	return errors;
}

/** allauth headless's answer holds this error code (`errors[].code`). */
export function hasHeadlessCode(body: unknown, code: string): boolean {
	const list = (body as { errors?: { code?: string }[] } | null)?.errors ?? [];
	return list.some((error) => error.code === code);
}

/** The recovery API's form errors (`errors.<field>[]`, `__all__` for the form), first message each. */
export function formErrors(body: unknown): Record<string, string> {
	const errors: Record<string, string> = {};
	const map = (body as { errors?: Record<string, string[]> } | null)?.errors ?? {};
	for (const [field, messages] of Object.entries(map)) {
		if (messages.length) errors[field === '__all__' ? '' : field] = messages[0];
	}
	return errors;
}
