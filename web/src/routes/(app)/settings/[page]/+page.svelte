<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/settings/settings.css';
	import '#lib/ui/switch.css';
	import LeaveGuard from '#lib/settings/LeaveGuard.svelte';
	import { SETTINGS_ICONS } from '#lib/settings/icons.ts';
	import { BASE } from '#lib/paths.ts';
	import { st } from '#lib/settings/strings.ts';
	import type { PageProps } from './$types';

	/**
	 * Settings (P4-J), as the Django pages (users/*.html): the settings nav
	 * (scrolling chips on phones) and one page (+page.ts loads its component).
	 * Pages the web does not draw yet keep their Django links.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);

	const hrefFor = (item: { slug: string; href: string; web: boolean }) =>
		item.web ? `${BASE}/settings/${item.slug}` : item.href;

	const items = $derived(screen.nav.flatMap((section) => section.items));

	// The phone chips scroll the current page's chip into view.
	function showCurrent(node: HTMLElement) {
		node.querySelector('[aria-current="page"]')?.scrollIntoView({ block: 'nearest', inline: 'center' });
	}
</script>

<svelte:head><title>{screen.title} - Floppy</title></svelte:head>

<!-- 1156px: the 220px nav, a 32px gap and an 840px column, so cards never stretch. -->
<main class="mx-auto max-w-[1156px] px-4 pt-6 md:px-8 md:pt-8">
	<h1 class="ct-page-title mb-5">{st.settings}<span class="sr-only">: {screen.title}</span></h1>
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
			{#if data.Page}
				<data.Page {screen} />
			{/if}
		</div>
	</div>
	<LeaveGuard />
</main>
