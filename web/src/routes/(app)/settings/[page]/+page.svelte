<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/settings/settings.css';
	import '#lib/ui/switch.css';
	import { SETTINGS_ICONS } from '#lib/settings/icons.ts';
	import { BASE } from '#lib/paths.ts';
	import { st } from '#lib/settings/strings.ts';
	import type { Component } from 'svelte';
	import type { SettingsScreen } from '#lib/settings/types.ts';
	import type { PageProps } from './$types';

	/**
	 * Settings (P4-J), as the Django pages (users/*.html): the settings nav
	 * (scrolling chips on phones) and one page, loaded on its own. Pages the web does
	 * not draw yet keep their Django links.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);

	const pages = {
		account: () => import('#lib/settings/Account.svelte'),
		appearance: () => import('#lib/settings/Appearance.svelte'),
		notifications: () => import('#lib/settings/Notifications.svelte'),
		sidebar: () => import('#lib/settings/MediaTypes.svelte'),
		preferences: () => import('#lib/settings/Preferences.svelte'),
		metadata: () => import('#lib/settings/Metadata.svelte'),
		export: () => import('#lib/settings/Export.svelte'),
		'connected-apps': () => import('#lib/settings/ConnectedApps.svelte'),
		advanced: () => import('#lib/settings/Advanced.svelte'),
		integrations: () => import('#lib/settings/Integrations.svelte'),
		rss: () => import('#lib/settings/Rss.svelte'),
		import: () => import('#lib/settings/Import.svelte'),
		about: () => import('#lib/settings/About.svelte')
	} as const;
	type PageModule = { default: Component<{ screen: SettingsScreen }> };

	// The page component and the screen it was loaded for, set together: a
	// page never sees another page's screen while the next one loads.
	let view = $state<{ Page: PageModule['default']; screen: SettingsScreen } | null>(null);
	$effect(() => {
		const current = screen;
		const load = pages[current.page as keyof typeof pages] as (() => Promise<PageModule>) | undefined;
		if (!load) {
			view = null;
			return;
		}
		let stale = false;
		void load().then((module) => {
			if (!stale) view = { Page: module.default, screen: current };
		});
		return () => {
			stale = true;
		};
	});

	const hrefFor = (item: { slug: string; href: string; web: boolean }) =>
		item.web ? `${BASE}/settings/${item.slug}` : item.href;

	const items = $derived(screen.nav.flatMap((section) => section.items));

	// The phone chips scroll the current page's chip into view.
	function showCurrent(node: HTMLElement) {
		node.querySelector('[aria-current="page"]')?.scrollIntoView({ block: 'nearest', inline: 'center' });
	}
</script>

<svelte:head><title>{screen.title} - Floppy</title></svelte:head>

<main class="mx-auto max-w-[1920px] px-4 pt-6 md:px-8 md:pt-8">
	<h1 class="ct-page-title mb-5">{st.settings}</h1>
	<div class="ct-settings">
		<nav class="ct-settings-nav" aria-label={st.sections}>
			{#each screen.nav as section (section.label)}
				<div>
					<h2>{section.label}</h2>
					{#each section.items as item (item.slug)}
						{@const Icon = SETTINGS_ICONS[item.slug]}
						<a
							href={hrefFor(item)}
							aria-current={item.slug === screen.page ? 'page' : undefined}
							data-sveltekit-reload={item.web ? undefined : ''}
						>
							{#if Icon}<Icon class="size-4" aria-hidden="true" />{/if}
							{item.label}
						</a>
					{/each}
				</div>
			{/each}
		</nav>
		<nav class="ct-settings-chips" aria-label={st.sections} {@attach showCurrent}>
			{#each items as item (item.slug)}
				{@const Icon = SETTINGS_ICONS[item.slug]}
				<a
					href={hrefFor(item)}
					aria-current={item.slug === screen.page ? 'page' : undefined}
					data-sveltekit-reload={item.web ? undefined : ''}
				>
					{#if Icon}<Icon class="size-4" aria-hidden="true" />{/if}
					{item.label}
				</a>
			{/each}
		</nav>
		<div class="ct-settings-page">
			{#if view}
				<view.Page screen={view.screen} />
			{/if}
		</div>
	</div>
</main>
