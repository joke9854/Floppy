<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/styles/cards.css';
	import '#lib/home/home.css';
	import Activity from '@lucide/svelte/icons/activity';
	import Bell from '@lucide/svelte/icons/bell';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Search from '@lucide/svelte/icons/search';
	import { invalidate } from '$app/navigation';
	import AiringRow from '#lib/home/AiringRow.svelte';
	import NowPlayingPill from '#lib/home/NowPlayingPill.svelte';
	import ComingCard from '#lib/home/ComingCard.svelte';
	import RecentCard from '#lib/home/RecentCard.svelte';
	import ProgressCard from '#lib/home/ProgressCard.svelte';
	import Row from '#lib/home/Row.svelte';
	import { BASE } from '#lib/paths.ts';
	import { t } from '#lib/strings.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const home = $derived(data.home);
	let kind = $state<'all' | 'movie' | 'show'>('all');
	const inProgress = $derived(
		kind === 'all' ? home.in_progress : home.in_progress.filter((card) => card.kind === kind)
	);
	// Phones show the first three; two columns of three from md (A1), three of
	// two on wide screens. Both are drawn and CSS shows one: no layout shift.
	const columnsOf = (size: number) =>
		[0, 1, 2].map((index) => home.airing.slice(index * size, index * size + size)).filter((column) => column.length);
	const airingLayouts = $derived([
		{ count: 2, columns: columnsOf(3).slice(0, 2) },
		{ count: 3, columns: columnsOf(2) }
	]);
	const empty = $derived(
		!home.in_progress.length && !home.airing.length && !home.recent.length && !home.coming_soon.length
	);
	const { catch_up, catch_up_shows, airing_count } = $derived(home.summary);

	// Read Home again after a check (the save cleared Django's copy, so it
	// builds a new one: the check shows green meanwhile). One read for checks
	// close together, and none left over from below: two at once build it twice.
	let next: ReturnType<typeof setTimeout> | undefined;
	function refreshSoon() {
		clearTimeout(next);
		next = setTimeout(() => invalidate('floppy:home'), 200);
	}

	// The sections are a saved copy Django is rebuilding: read them again soon,
	// a few times at most (each answer runs this again).
	let rereads = 0;
	$effect(() => {
		if (!home.refreshing) {
			rereads = 0;
			return;
		}
		if (rereads >= 4) return;
		clearTimeout(next);
		next = setTimeout(() => {
			rereads++;
			invalidate('floppy:home');
		}, 3000);
		return () => clearTimeout(next);
	});

	// A poster card's custom lists dialog (Discover's), loaded on first use so
	// Home's bundle stays within budget, and its status change.
	let listsUrl = $state<string | null>(null);
	let listsUsed = $state(false);
	const openLists = (url: string) => {
		listsUsed = true;
		listsUrl = url;
	};
	const refresh = () => invalidate('floppy:home');
</script>

<svelte:head>
	<title>{t.home} · Floppy</title>
</svelte:head>

<!-- Phones: Django's top search bar. With no media_type, Search uses the
     user's last search type, and its page has the type switch. -->
<div
	class="sticky top-0 z-30 border-b border-white/6 bg-[rgb(28_27_34/72%)] px-4 py-3 backdrop-blur-[16px] backdrop-saturate-[1.4] md:hidden"
>
	<form method="get" action="{BASE}/search" role="search" class="relative">
		<Search class="pointer-events-none absolute top-1/2 left-3 size-5 -translate-y-1/2 text-muted" aria-hidden="true" />
		<input
			type="search"
			name="q"
			placeholder={t.search}
			aria-label={t.search}
			autocomplete="off"
			class="ct-focus h-10 w-full rounded-ct-sm bg-panel pr-4 pl-10 text-sm text-text-secondary placeholder:text-muted"
		/>
	</form>
</div>

<main class="ct-home mx-auto max-w-[1920px] px-4 pt-6 md:px-8 md:pt-8" data-mobile-grid={home.mobile_grid_layout}>
	<header class="ct-page-head mb-6 sm:mb-8">
		<!-- Basis 0: on phones the head wraps for the Now Playing pill, and the
		     title must keep the avatar beside it rather than push it down. -->
		<div class="min-w-0 max-sm:flex-[1_1_0%]">
			<h1 class="ct-page-title">{t.home}</h1>
			{#if catch_up || airing_count}
				<p class="ct-page-sub">
					{#if catch_up}{t.catchUp(catch_up, catch_up_shows)}{/if}
					{#if catch_up && airing_count}·{/if}
					{#if airing_count}{t.airingCount(airing_count)}{/if}
				</p>
			{/if}
		</div>
		<NowPlayingPill initial={data.nowPlaying} onchange={() => invalidate('floppy:home')} />
		<a href="/settings/notifications" class="ct-page-bell" aria-label={t.notifications} title={t.notifications}>
			<Bell class="size-6" aria-hidden="true" />
		</a>
		<a href="/settings/account" class="ct-page-account" aria-label={t.accountSettings}>
			<span
				class="flex size-10 items-center justify-center rounded-full bg-avatar text-sm font-bold text-white"
				aria-hidden="true"
			>
				{data.username.slice(0, 2).toUpperCase()}
			</span>
		</a>
	</header>

	{#if home.in_progress.length}
		<section class="ct-home-section" aria-labelledby="ct-progress-title">
			<div class="ct-row-head">
				<h2 id="ct-progress-title" class="ct-row-title">{t.inProgress}</h2>
			</div>
			{#if home.in_progress_kinds.length > 1}
				<div class="ct-status-tabs" role="group" aria-label={t.filterInProgress}>
					{#each [['all', t.all], ['movie', t.movies], ['show', t.shows]] as const as [value, label] (value)}
						<button type="button" class="ct-status-tab" aria-pressed={kind === value} onclick={() => (kind = value)}>
							{label}
						</button>
					{/each}
				</div>
			{/if}
			<Row labelledby="ct-progress-title" progress>
				<!-- Keyed by the episode too: once a watch is saved the card names
				     the next episode, a new card with a fresh check. -->
				{#each inProgress as card (`${card.key}:${card.episode?.season_number}:${card.episode?.episode_number}`)}
					<ProgressCard {card} layout={home.progress_card_layout} trackTime={home.track_time} onsaved={refreshSoon} />
				{/each}
			</Row>
		</section>
	{/if}

	{#if home.airing.length}
		<section class="ct-home-section" aria-labelledby="ct-airing-title">
			<div class="ct-row-head">
				<h2 id="ct-airing-title" class="ct-row-title">{t.airingThisWeek}</h2>
				<a href="/calendar" class="ct-row-link">{t.calendar}<ChevronRight class="size-4" aria-hidden="true" /></a>
			</div>
			{#each airingLayouts as layout (layout.count)}
				<div class="ct-airing" data-columns={layout.count}>
					{#each layout.columns as column, index (index)}
						<ul class="ct-airing-list ct-card">
							{#each column as release (release.key)}
								<AiringRow {release} />
							{/each}
						</ul>
					{/each}
				</div>
			{/each}
		</section>
	{/if}

	{#if home.recent.length}
		<section class="ct-home-section" aria-labelledby="ct-recent-title">
			<div class="ct-row-head">
				<h2 id="ct-recent-title" class="ct-row-title">{t.recentlyWatched}</h2>
				<a href="/history" class="ct-row-link">{t.history}<ChevronRight class="size-4" aria-hidden="true" /></a>
			</div>
			<Row labelledby="ct-recent-title">
				{#each home.recent as card (card.key)}
					<RecentCard {card} statuses={home.statuses} onlists={openLists} onchanged={refresh} />
				{/each}
			</Row>
		</section>
	{/if}

	{#if home.coming_soon.length}
		<section class="ct-home-section" aria-labelledby="ct-coming-title">
			<div class="ct-row-head">
				<h2 id="ct-coming-title" class="ct-row-title">{t.comingSoon}</h2>
			</div>
			<Row labelledby="ct-coming-title">
				{#each home.coming_soon as release (release.key)}
					<ComingCard {release} statuses={home.statuses} onlists={openLists} onchanged={refresh} />
				{/each}
			</Row>
		</section>
	{/if}

	{#if empty}
		<div class="flex flex-col items-center justify-center rounded-ct-md bg-surface px-4 py-16 sm:py-32">
			<div class="mx-auto mb-4 flex size-16 items-center justify-center rounded-full bg-surface-strong">
				<Activity class="size-8 text-muted" aria-hidden="true" />
			</div>
			<h2 class="mb-2 text-xl font-semibold">{t.homeEmptyTitle}</h2>
			<p class="max-w-md text-center text-muted">{t.homeEmptyBody}</p>
		</div>
	{/if}
</main>

{#if listsUsed}
	{#await import('#lib/discover/ListsDialog.svelte') then { default: ListsDialog }}
		<ListsDialog bind:url={listsUrl} />
	{/await}
{/if}
