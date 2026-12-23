import type { Component } from 'svelte';
import type { SettingsScreen } from './types.ts';

type SettingsPage = Component<{ screen: SettingsScreen }>;

/** Each settings page's component, loaded on its own. */
const pages: Record<string, () => Promise<{ default: SettingsPage }>> = {
	account: () => import('./Account.svelte'),
	appearance: () => import('./Appearance.svelte'),
	notifications: () => import('./Notifications.svelte'),
	sidebar: () => import('./MediaTypes.svelte'),
	preferences: () => import('./Preferences.svelte'),
	metadata: () => import('./Metadata.svelte'),
	export: () => import('./Export.svelte'),
	'connected-apps': () => import('./ConnectedApps.svelte'),
	advanced: () => import('./Advanced.svelte'),
	integrations: () => import('./Integrations.svelte'),
	rss: () => import('./Rss.svelte'),
	import: () => import('./Import.svelte'),
	about: () => import('./About.svelte')
};

export async function loadSettingsPage(slug: string): Promise<SettingsPage | null> {
	return (await pages[slug]?.())?.default ?? null;
}
