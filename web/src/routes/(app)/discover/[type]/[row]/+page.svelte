<script lang="ts">
	import '#lib/styles/cards.css';
	import '#lib/styles/screen.css';
	import '#lib/library/library.css';
	import '#lib/discover/discover.css';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import { tick } from 'svelte';
	import { afterNavigate } from '$app/navigation';
	import { DiscoverActions } from '#lib/discover/actions.svelte.ts';
	import DiscoverCard from '#lib/discover/DiscoverCard.svelte';
	import ListsDialog from '#lib/discover/ListsDialog.svelte';
	import Toast from '#lib/discover/Toast.svelte';
	import { dc } from '#lib/discover/strings.ts';
	import { rowApiPath, type DiscoverRowPage } from '#lib/discover/types.ts';
	import { BASE } from '#lib/paths.ts';
	import { t } from '#lib/strings.ts';
	import type { PageProps, Snapshot } from './$types';

	/**
	 * A Discover row's See All page: its titles as a grid, the next ones
	 * loaded well before the end comes into view, with the same quick actions
	 * as on Discover.
	 */
	let { data }: PageProps = $props();

	const AHEAD = 1200;

	type Pages = { for: DiscoverRowPage; cards: DiscoverRowPage['cards']; cursor: string };
	let loaded = $state.raw<Pages | null>(null);
	const list = $derived(data.list);
	const pages = $derived<Pages>(loaded?.for === list ? loaded : { for: list, cards: list.cards, cursor: list.cursor });
	const actions = new DiscoverActions(() => list);
	const cards = $derived(pages.cards.filter((card) => !actions.removed.has(card.key)));
	let loading = $state(false);
	let loadFailed = $state(false);
	let listsUrl = $state<string | null>(null);

	/** Adds a page's titles; one the list already shows stays where it is. */
	function append(next: DiscoverRowPage) {
		const shown = new Set(pages.cards.map((card) => card.key));
		loaded = {
			for: list,
			cards: [...pages.cards, ...next.cards.filter((card) => !shown.has(card.key))],
			cursor: next.cursor
		};
	}

	async function loadMore(end: HTMLElement) {
		if (loading) return;
		loading = true;
		loadFailed = false;
		const current = list;
		try {
			// A page can come back short (tracked titles are left out): go on
			// until the end is far enough away again.
			while (pages.cursor && end.isConnected && end.getBoundingClientRect().top < innerHeight + AHEAD) {
				const response = await fetch(rowApiPath(current.media_type, current.key, pages.cursor), {
					credentials: 'same-origin'
				});
				if (!response.ok) throw new Error(String(response.status));
				const next: DiscoverRowPage = await response.json();
				if (current !== list) break;
				append(next);
				await tick();
			}
		} catch {
			loadFailed = true;
		} finally {
			loading = false;
		}
	}

	function revealed(node: HTMLElement) {
		const observer = new IntersectionObserver(
			(entries) => {
				if (entries.some((entry) => entry.isIntersecting)) loadMore(node);
			},
			{ rootMargin: `${AHEAD}px 0px` }
		);
		observer.observe(node);
		return { destroy: () => observer.disconnect() };
	}

	// Back from a title: the pages read so far, at the place they were left.
	export const snapshot: Snapshot<{ cards: Pages['cards']; cursor: string; removed: string[]; top: number }> = {
		capture: () => ({
			cards: pages.cards,
			cursor: pages.cursor,
			removed: [...actions.removed],
			top: scrollY
		}),
		restore: async (saved) => {
			for (const key of saved.removed) actions.removed.add(key);
			loaded = { for: list, cards: saved.cards, cursor: saved.cursor };
			await tick();
			scrollTo(0, saved.top);
		}
	};

	let fromApp = false;
	afterNavigate(({ from }) => {
		if (from) fromApp = true;
	});

	/** Back goes where the reader came from (Discover, as it was scrolled). */
	function back(event: MouseEvent) {
		if (fromApp && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
			event.preventDefault();
			history.back();
		}
	}
</script>

<svelte:head><title>{list.title} - Floppy</title></svelte:head>

<main class="mx-auto max-w-[1920px] px-4 pt-6 pb-10 md:px-8 md:pt-8">
	<div class="ct-discover-list-head">
		<!-- No preload: a hover would build Discover for a press that goes back in history. -->
		<a
			class="ct-discover-list-back ct-glass-control"
			href="{BASE}/discover"
			data-sveltekit-preload-data="false"
			onclick={back}
			aria-label={t.back}
		>
			<ChevronLeft class="size-5" aria-hidden="true" />
		</a>
		<div class="min-w-0">
			<h1 class="ct-page-title">{list.title}</h1>
			<p class="ct-page-sub">{list.media_type_label}</p>
		</div>
	</div>

	{#if cards.length}
		<div class="ct-library-grid" data-phone-grid={data.mobileGrid}>
			{#each cards as card (card.key)}
				<DiscoverCard
					{card}
					square={list.square}
					busy={actions.busy === card.key}
					onaction={(action, target) => actions.act(action, target.key, target.key, target.action)}
					onlists={(target) => (listsUrl = target.lists_url)}
				/>
			{/each}
		</div>
	{:else if !pages.cursor}
		<div class="ct-discover-empty">
			<h2>{dc.listEmptyTitle}</h2>
			<p>{dc.listEmptyBody}</p>
		</div>
	{/if}
	{#if pages.cursor}
		<div class="ct-library-more" use:revealed role="status">
			{loadFailed ? t.loadMoreFailed : t.loadingMore}
		</div>
	{/if}
</main>

<ListsDialog bind:url={listsUrl} />
<Toast {actions} />
