<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/search/search.css';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Disc3 from '@lucide/svelte/icons/disc-3';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import Plus from '@lucide/svelte/icons/plus';
	import SearchIcon from '@lucide/svelte/icons/search';
	import User from '@lucide/svelte/icons/user';
	import { BASE } from '#lib/paths.ts';
	import StatusChip from '#lib/home/StatusChip.svelte';
	import { STATUS_LOOKS } from '#lib/media/status.ts';
	import RotateCw from '@lucide/svelte/icons/rotate-cw';
	import { detailHref, reloadFor } from '#lib/shell/nav.ts';
	import { sr } from '#lib/search/strings.ts';
	import { searchQuery, sourceLabel, type SearchRow } from '#lib/search/types.ts';
	import { openTrack } from '#lib/track/open.svelte.ts';
	import { afterNavigate } from '$app/navigation';
	import { recordSearch, type PastSearch } from '#lib/search/history.ts';
	import RecentSearches from '#lib/search/RecentSearches.svelte';
	import type { PageProps } from './$types';
	import { fadeIn } from '#lib/media/fade.ts';

	/**
	 * Search (P4-M1), as the Django page (app/search.html): the field, the
	 * type and Source chips, the library matches, the provider results with
	 * numbered pages, and the music groups. Everything is a link or a GET
	 * form: the URL holds the search, nothing runs while typing.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);
	const music = $derived(screen.music);
	const page = $derived(screen.results.page);
	const total = $derived(screen.results.total_pages);
	const typeLabel = $derived(screen.search_types.find((type) => type.value === screen.media_type)?.label ?? '');
	const hasLocal = $derived(screen.local.rows.length > 0);
	const hasMusic = $derived(
		!!music &&
			(music.local_artists.rows.length > 0 ||
				music.local_albums.rows.length > 0 ||
				music.online_artists.length > 0 ||
				music.online_releases.length > 0)
	);
	const empty = $derived(music ? !hasMusic : !hasLocal && screen.results.rows.length === 0);

	const href = (params: { media_type?: string; source?: string | null; page?: number }) =>
		`${BASE}/search${searchQuery({ q: screen.query, ...params })}`;
	const withSource = $derived(screen.source);

	// The history, shown while the field is empty.
	let changed = $state.raw<{ for: typeof screen; history: PastSearch[] } | null>(null);
	const past = {
		get history() {
			return changed?.for === screen ? changed.history : screen.history;
		},
		set history(history: PastSearch[]) {
			changed = { for: screen, history };
		}
	};
	let typed = $state<string | null>(null);
	const showPast = $derived(!(typed ?? screen.query).trim() && past.history.length > 0);

	// A search counts once its results are on screen; coming back to one does not.
	afterNavigate(({ type }) => {
		typed = null;
		const shown = screen;
		if (type === 'popstate' || !shown.query.trim()) return;
		recordSearch(shown.query, shown.media_type).then(
			(history) => (changed = { for: shown, history }),
			// Not recorded: the results matter more.
			() => {}
		);
	});

	/** The status a music card's slug ("in-progress") stands for. */
	const statusOf = (slug: string | null) =>
		slug ? Object.keys(STATUS_LOOKS).find((status) => STATUS_LOOKS[status]!.slug === slug) : null;
</script>

<svelte:head><title>Search - Floppy</title></svelte:head>

{#snippet row(item: SearchRow)}
	{@const link = detailHref(item.url)}
	<div class="ct-search-row">
		<a href={link} data-sveltekit-reload={reloadFor(link)} class="ct-search-row__link">
			<img
				class="ct-search-row__poster ct-fade-img"
				src={item.image}
				alt=""
				width="44"
				height="64"
				loading="lazy"
				decoding="async"
				use:fadeIn
			/>
			<span class="ct-search-row__text">
				<span class="ct-search-row__title">{item.title}</span>
				<span class="ct-search-row__meta">{item.meta}</span>
			</span>
			{#if item.tracked}
				<span class="ct-search-row__state" data-status={item.status ?? ''}>
					<span class="ct-search-dot" aria-hidden="true"></span>
					<span class="ct-search-row__state-text">
						{#if item.state_line}<span>{item.state_line}</span>{/if}
						<small>{item.status_label}</small>
					</span>
				</span>
				<ChevronRight class="ct-search-row__chevron size-4" aria-hidden="true" />
			{/if}
		</a>
		{#if !item.tracked}
			<button
				type="button"
				class="ct-search-row__add"
				aria-label={sr.addLabel(item.title)}
				onclick={() =>
					openTrack({
						mediaType: item.track.media_type,
						source: item.track.source,
						mediaId: item.track.media_id
					})}
			>
				<Plus class="size-4" aria-hidden="true" />
				{sr.add}
			</button>
		{/if}
	</div>
{/snippet}

{#snippet card(opts: {
	title: string;
	sub?: string | null;
	extra?: string | null;
	image: string | null;
	url: string | null;
	square?: boolean;
	status?: string | null;
	score?: string | null;
	local?: boolean;
})}
	{@const link = opts.url ? (opts.local ? detailHref(opts.url) : opts.url) : null}
	{#snippet body()}
		<span class="ct-search-card__art" style:display="block">
			{#if opts.image}
				<img class="ct-fade-img" src={opts.image} alt="" loading="lazy" decoding="async" use:fadeIn />
			{:else}
				<!-- No artwork: a person or a disc, as the Django cards. -->
				{@const Placeholder = opts.square ? Disc3 : User}
				<Placeholder class="ct-search-card__placeholder" aria-hidden="true" />
			{/if}
		</span>
		{#if opts.status !== undefined}<StatusChip status={statusOf(opts.status)} />{/if}
		<span class="ct-search-card__body" style:display="block">
			<span class="ct-search-card__title">{opts.title}</span>
			{#if opts.score}<span class="ct-search-card__score">★ {opts.score}</span>{/if}
			{#if opts.sub}<span class="ct-search-card__sub" style:display="block">{opts.sub}</span>{/if}
			{#if opts.extra}<span class="ct-search-card__sub" style:display="block">{opts.extra}</span>{/if}
		</span>
	{/snippet}
	{#if link}
		<a
			href={link}
			data-sveltekit-reload={reloadFor(link)}
			class="ct-search-card"
			class:ct-search-card--square={opts.square}
		>
			{@render body()}
		</a>
	{:else}
		<div class="ct-search-card" class:ct-search-card--square={opts.square}>
			{@render body()}
		</div>
	{/if}
{/snippet}

<main class="mx-auto max-w-[1920px] px-4 pt-6 pb-16 md:px-8 md:pt-8">
	<div class="ct-search-head">
		<h1 class="ct-page-title">{sr.title}</h1>
		<form method="get" action="{BASE}/search" class="ct-search-field" role="search">
			<SearchIcon class="size-5 shrink-0" aria-hidden="true" />
			<!-- svelte-ignore a11y_autofocus -->
			<input
				type="search"
				name="q"
				value={screen.query}
				placeholder={sr.placeholder(typeLabel)}
				aria-label={sr.title}
				autocomplete="off"
				autofocus={!screen.query}
				oninput={(event) => (typed = event.currentTarget.value)}
			/>
			<input type="hidden" name="media_type" value={screen.media_type} />
			{#if withSource}<input type="hidden" name="source" value={withSource} />{/if}
		</form>
		<div class="ct-search-bar">
			<nav class="ct-search-segment" aria-label={sr.mediaType}>
				{#each screen.search_types as type (type.value)}
					<a
						href={`${BASE}/search${searchQuery({ q: screen.query, media_type: type.value })}`}
						aria-current={screen.media_type === type.value ? 'page' : undefined}
					>
						{type.label}
					</a>
				{/each}
			</nav>
			{#if screen.source_options.length > 1}
				<div class="ct-search-source">
					<span>{sr.source}</span>
					<nav class="ct-search-segment" aria-label={sr.source}>
						{#each screen.source_options as option (option.value)}
							<a
								href={href({ media_type: screen.media_type, source: option.value })}
								aria-current={screen.source === option.value ? 'page' : undefined}
							>
								{sourceLabel(option)}
							</a>
						{/each}
					</nav>
				</div>
			{/if}
		</div>
	</div>

	{#if screen.error}
		<div class="ct-search-notice" role="alert">
			<p>{screen.error}</p>
			<a href={href({ media_type: screen.media_type, source: withSource, page })} data-sveltekit-reload>
				<RotateCw class="size-4" aria-hidden="true" />
				{sr.retry}
			</a>
		</div>
	{/if}

	{#if showPast}<RecentSearches bind:history={past.history} />{/if}

	{#if music}
		{#if music.local_artists.rows.length || music.local_albums.rows.length}
			<section class="ct-search-group">
				<h2 class="ct-search-group__title">{sr.library}</h2>
				{#if music.local_artists.rows.length}
					<div class="ct-search-subgroup">
						<div class="ct-search-music-head">
							<h3>{sr.artists}</h3>
							<small>
								{sr.count(music.local_artists.total)}
								{#if music.local_artists.total > music.local_artists.rows.length}
									{sr.showingFirst(music.local_artists.rows.length)}
								{/if}
							</small>
						</div>
						<div class="ct-search-cards">
							{#each music.local_artists.rows as artist (artist.url)}
								{@render card({
									title: artist.name,
									image: artist.image,
									url: artist.url,
									status: artist.status,
									score: artist.score,
									local: true
								})}
							{/each}
						</div>
					</div>
				{/if}
				{#if music.local_albums.rows.length}
					<div class="ct-search-subgroup">
						<div class="ct-search-music-head">
							<h3>{sr.albums}</h3>
							<small>
								{sr.count(music.local_albums.total)}
								{#if music.local_albums.total > music.local_albums.rows.length}
									{sr.showingFirst(music.local_albums.rows.length)}
								{/if}
							</small>
						</div>
						<div class="ct-search-cards">
							{#each music.local_albums.rows as album (album.url)}
								{@render card({
									title: album.title,
									sub: album.subtitle,
									image: album.image,
									url: album.url,
									status: album.status,
									score: album.score,
									square: true,
									local: true
								})}
							{/each}
						</div>
					</div>
				{/if}
			</section>
		{/if}
		{#if music.online_artists.length || music.online_releases.length}
			<section class="ct-search-group">
				<h2 class="ct-search-group__title">{sr.onlineResults}</h2>
				{#if music.online_artists.length}
					<div class="ct-search-subgroup">
						<div class="ct-search-music-head"><h3>{sr.artists}</h3></div>
						<div class="ct-search-cards">
							{#each music.online_artists as artist, i (`${i}:${artist.name}`)}
								{@render card({
									title: artist.name,
									sub: artist.subtitle,
									extra: artist.disambiguation,
									image: artist.image,
									url: artist.url
								})}
							{/each}
						</div>
					</div>
				{/if}
				{#if music.online_releases.length}
					<div class="ct-search-subgroup">
						<div class="ct-search-music-head"><h3>{sr.albums}</h3></div>
						<div class="ct-search-cards">
							{#each music.online_releases as release, i (`${i}:${release.title}`)}
								{@render card({
									title: release.title,
									sub: release.subtitle,
									image: release.image,
									url: release.url,
									square: true
								})}
							{/each}
						</div>
					</div>
				{/if}
			</section>
		{/if}
	{:else}
		{#if hasLocal}
			<section class="ct-search-group">
				<h2 class="ct-search-group__title">{sr.library}</h2>
				<div class="ct-search-list">
					{#each screen.local.rows as item, i (`${i}:${item.url}`)}
						{@render row(item)}
					{/each}
				</div>
			</section>
		{/if}

		{#if screen.results.rows.length}
			<section class="ct-search-group">
				<h2 class="ct-search-group__title">{hasLocal ? sr.moreResults : sr.results}</h2>
				<div class="ct-search-list">
					{#each screen.results.rows as item, i (`${i}:${item.url}`)}
						{@render row(item)}
					{/each}
				</div>
			</section>

			{#if total > 1}
				<nav class="ct-search-pager" aria-label={sr.pages}>
					{#if page > 1}
						<a
							href={href({ media_type: screen.media_type, source: withSource, page: page - 1 })}
							aria-label={sr.previous}
						>
							<ChevronLeft class="size-5" aria-hidden="true" />
						</a>
					{:else}
						<span aria-disabled="true"><ChevronLeft class="size-5" aria-hidden="true" /></span>
					{/if}
					{#each screen.results.pages as n, i (`${i}:${n}`)}
						{#if n}
							<a
								href={href({ media_type: screen.media_type, source: withSource, page: n })}
								aria-current={n === page ? 'page' : undefined}
							>
								{n}
							</a>
						{:else}
							<span aria-hidden="true"><Ellipsis class="size-5" /></span>
						{/if}
					{/each}
					{#if page < total}
						<a href={href({ media_type: screen.media_type, source: withSource, page: page + 1 })} aria-label={sr.next}>
							<ChevronRight class="size-5" aria-hidden="true" />
						</a>
					{:else}
						<span aria-disabled="true"><ChevronRight class="size-5" aria-hidden="true" /></span>
					{/if}
				</nav>
				<p class="ct-search-pageinfo">{sr.pageOf(page, total, screen.results.total_results)}</p>
			{/if}
		{/if}
	{/if}

	{#if empty && !screen.error && !(showPast && !screen.query)}
		<div class="ct-search-empty">
			<div class="ct-search-empty__icon"><SearchIcon class="size-8" aria-hidden="true" /></div>
			{#if screen.query}
				<h2>{sr.noResults}</h2>
				<p>{sr.noMatches(screen.query)}</p>
			{:else}
				<h2>{sr.startTitle}</h2>
				<p>{sr.startBody}</p>
			{/if}
		</div>
	{/if}
</main>
