import { loadSettingsPage } from '#lib/settings/pages.ts';
import type { PageLoad } from './$types';

/**
 * The page's component comes with its data: the server draws the whole page,
 * a page never sees another page's screen, and a file that cannot load shows
 * the error page with Try again.
 */
export const load: PageLoad = async ({ data }) => ({ ...data, Page: await loadSettingsPage(data.screen.page) });
