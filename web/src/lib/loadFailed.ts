import { error } from '@sveltejs/kit';

/**
 * Fail a page load from an API answer that is not ok. A provider with no
 * credentials yet (503 `reason: not_configured`) shows its own advice and a
 * link to Settings > Metadata, as the Django error page does; anything else
 * says the page could not load.
 */
export async function loadFailed(response: Response): Promise<never> {
	let advice = '';
	if (response.status === 503) {
		try {
			const body = (await response.json()) as { reason?: unknown; provider_message?: unknown };
			if (body.reason === 'not_configured' && typeof body.provider_message === 'string') {
				advice = body.provider_message;
			}
		} catch {
			// Not JSON: the plain message below.
		}
	}
	if (advice) error(503, { message: advice, settings: 'metadata' });
	error(response.status >= 500 ? 503 : response.status, 'This page could not load.');
}
