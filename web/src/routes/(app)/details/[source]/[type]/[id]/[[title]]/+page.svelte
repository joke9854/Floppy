<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/styles/cards.css';
	import '#lib/details/details.css';
	import Check from '@lucide/svelte/icons/check';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Link from '@lucide/svelte/icons/link';
	import Play from '@lucide/svelte/icons/play';
	import SlidersHorizontal from '@lucide/svelte/icons/sliders-horizontal';
	import { onMount } from 'svelte';
	import { replaceState } from '$app/navigation';
	import { page } from '$app/state';
	import {
		detailApiPath,
		publicQuery,
		withQuery,
		formWatchNow,
		seasonApiPath,
		type DetailTrailer,
		type DetailSeason,
		type DetailSections,
		type DetailShell
	} from '#lib/details/api.ts';
	import Dialog from '#lib/ui/LazyDialog.svelte';
	import { lazyAccent } from '#lib/media/lazyAccent.ts';
	import { csrfToken } from '#lib/csrf.ts';
	import { markWatched, type CheckOutcome, type Click } from '#lib/home/check.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import { detailHref, libraryHref } from '#lib/shell/nav.ts';
	import { t } from '#lib/strings.ts';
	import { dt } from '#lib/details/strings.ts';
	import { openTrack, preloadTrack } from '#lib/track/open.svelte.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	/** What the hero opened lazily: the sessions dialog or a ratings graph (P4-L3b). */
	let lazy = $state<{ query?: string; graph?: { kind: 'provider' | 'trakt' | 'imdb'; url: string } } | null>(null);

	function trackTitle() {
		openTrack({ mediaType: shell.media_type, source: shell.source, mediaId: shell.media_id });
	}

	// The hero, refreshed after a watch is saved (the next episode moves on).
	let fresh = $state.raw<{ for: DetailShell; shell: DetailShell } | null>(null);
	const shell = $derived(fresh?.for === data.shell ? fresh.shell : data.shell);

	// The sections stream in after first paint (undefined while they load).
	let resolved = $state.raw<{ for: Promise<DetailSections | null>; value: DetailSections | null } | null>(null);
	$effect(() => {
		const pending = data.sections;
		pending.then((value) => {
			if (data.sections === pending) resolved = { for: pending, value };
		});
	});
	const sections = $derived(resolved?.for === data.sections ? resolved.value : undefined);

	// The season on screen: the sections' own, until a pill or "Show more"
	// loads another batch.
	let seasonState = $state.raw<{
		for: DetailSections | null | undefined;
		season: DetailSeason | null;
		selected: number | null;
		loading: boolean;
		failed: boolean;
	} | null>(null);
	const current = $derived(
		seasonState && seasonState.for === sections
			? seasonState
			: {
					for: sections,
					season: sections?.season ?? null,
					selected: sections?.season?.number ?? null,
					loading: false,
					failed: false
				}
	);

	async function readSeason(query: string): Promise<DetailSeason | null> {
		const response = await fetch(
			withQuery(
				seasonApiPath(shell.media_type === 'anime' ? 'anime' : 'tv', shell.source, shell.media_id, query),
				publicQuery(page.url.searchParams)
			),
			{
				credentials: 'same-origin'
			}
		);
		if (!response.ok) throw new Error(String(response.status));
		return (await response.json()) as DetailSeason;
	}

	async function pickSeason(number: number) {
		if (number === current.selected && current.season) return;
		const forSections = sections;
		seasonState = { ...current, selected: number, loading: true, failed: false };
		const url = new URL(page.url.href);
		url.searchParams.set('season', String(number));
		replaceState(url, page.state);
		try {
			const season = await readSeason(`season=${number}`);
			if (forSections !== sections || seasonState?.selected !== number) return;
			seasonState = { for: sections, season, selected: number, loading: false, failed: false };
		} catch {
			seasonState = { ...current, loading: false, failed: true };
		}
	}

	async function showMore() {
		const season = current.season;
		if (!season?.load_more || current.loading) return;
		seasonState = { ...current, loading: true, failed: false };
		try {
			const next = await readSeason(season.load_more.querystring);
			if (!next) return;
			seasonState = {
				...current,
				season: { ...season, episodes: [...season.episodes, ...next.episodes], load_more: next.load_more },
				loading: false
			};
		} catch {
			seasonState = { ...current, loading: false, failed: true };
		}
	}

	// After a watch: the hero's next episode and the season's counts.
	async function refresh() {
		const forShell = data.shell;
		try {
			const response = await fetch(detailApiPath(shell.media_type, shell.source, shell.media_id), {
				credentials: 'same-origin'
			});
			if (response.ok && forShell === data.shell) {
				fresh = { for: data.shell, shell: (await response.json()) as DetailShell };
			}
			if (current.selected !== null) {
				const season = await readSeason(`season=${current.selected}`);
				if (season) seasonState = { ...current, season, loading: false, failed: false };
			}
		} catch {
			// The rows already show the watch; the counts catch up on the next load.
		}
	}

	// The hero's episode: the show's next one, else the first unwatched aired
	// episode of the season on screen (as ctShell.js does).
	const heroEpisode = $derived.by(() => {
		if (shell.action?.kind !== 'episode') return null;
		if (shell.action.episode) return shell.action.episode;
		const episode = current.season?.episodes.find((row) => !row.watched && row.aired && row.check);
		return episode?.check ?? null;
	});

	let heroBusy = $state(false);
	let heroDone = $state.raw<{ for: DetailShell } | null>(null);
	let heroProblem = $state<Exclude<CheckOutcome, 'saved'> | null>(null);
	let heroClick: Click | null = null;

	async function markHero() {
		const target = heroEpisode;
		if (!target || heroBusy) return;
		heroBusy = true;
		heroProblem = null;
		heroClick ??= { id: crypto.randomUUID(), at: new Date() };
		const outcome = await markWatched(target, heroClick, shell.track_time);
		heroBusy = false;
		if (outcome === 'saved') {
			heroClick = null;
			heroDone = { for: shell };
			await refresh();
		} else {
			heroProblem = outcome;
		}
	}

	// "Mark as watched" for a movie is the Django form, posted as is.
	let movieBusy = $state(false);
	// The form needs the CSRF token and the watch time, which only the
	// hydrated page fills in: a click before that would post an empty form.
	let hydrated = $state(false);
	onMount(() => (hydrated = true));
	async function markMovie(event: SubmitEvent) {
		event.preventDefault();
		if (movieBusy) return;
		movieBusy = true;
		const form = event.currentTarget as HTMLFormElement;
		(form.elements.namedItem('end_date') as HTMLInputElement).value = formWatchNow(new Date(), shell.track_time);
		try {
			(form.elements.namedItem('csrfmiddlewaretoken') as HTMLInputElement).value = await csrfToken();
		} catch {
			movieBusy = false;
			heroProblem = 'failed';
			return;
		}
		form.submit();
	}

	// The synopsis is clamped to 3 lines with Read more, as the Django page.
	// `synopsisClipped`: the clamp hides text.
	let synopsisOpen = $state(false);
	let synopsisClipped = $state(false);
	function measureClamp(node: HTMLElement) {
		const check = () => (synopsisClipped = node.scrollHeight > node.clientHeight + 1);
		const observer = new ResizeObserver(check);
		observer.observe(node);
		check();
		return { destroy: () => observer.disconnect() };
	}
	// Sections' row is fresher: it asks Streaming Availability, the shell only reads its cache.
	const watchOn = $derived(sections?.watch_on ?? shell.watch_on ?? null);
	const watchChips = $derived(watchOn ? [...watchOn.subscription, ...watchOn.rent_buy] : []);
	// Where to watch's side panel: every service (the hero shows three).
	let watchOpen = $state(false);
	const backdrop = $derived(shell.backdrop ?? sections?.backdrop ?? null);
	// fanart.tv's poster and title logo, from the cache or once the sections fetched them.
	const fanartPoster = $derived(shell.fanart_poster ?? sections?.fanart_poster ?? null);
	const logo = $derived(shell.logo ?? sections?.logo ?? null);
	// The logo on screen, or that would not load: by its address, as the page
	// keeps its state from one title to the next.
	let logoShown = $state('');
	let logoBroken = $state('');
	const titleLogo = $derived(logo && logo !== logoBroken ? logo : null);
	// The posters that would not load: fanart.tv's gives way to the provider's,
	// and that one to its type's icon.
	let brokenFanart = $state('');
	let brokenPoster = $state('');
	const overPoster = $derived(fanartPoster && fanartPoster !== brokenFanart ? fanartPoster : null);
	// fanart.tv's poster from the cache needs no other under it. One that comes
	// with the sections fades in over the provider's.
	const basePoster = $derived(!data.shell.fanart_poster || !overPoster);

	// Trailers load on their own (the page's ?fragment=trailers), TMDB titles only.
	let trailers = $state.raw<{ for: DetailShell; list: DetailTrailer[] } | null>(null);
	const trailerList = $derived(trailers?.for === data.shell ? trailers.list : []);
	let playing = $state<string | null>(null);
	$effect(() => {
		const forShell = data.shell;
		if (forShell.source !== 'tmdb') return;
		fetch(detailApiPath(forShell.media_type, forShell.source, forShell.media_id, 'trailers'), {
			credentials: 'same-origin'
		})
			.then((response) => (response.ok ? response.json() : { trailers: [] }))
			.then((body: { trailers: DetailTrailer[] }) => {
				if (data.shell === forShell) trailers = { for: forShell, list: body.trailers };
			})
			.catch(() => {});
	});

	// The season info dialog: a season's own read, opened from its cover.
	let seasonInfo = $state<{ number: number; info: DetailSeason['info'] | null } | null>(null);
	let seasonInfoOpen = $state(false);
	const seasonTitle = $derived(
		sections?.seasons.find((cover) => cover.number === seasonInfo?.number)?.label ?? dt.seasons
	);
	async function openSeasonInfo(number: number) {
		seasonInfo = { number, info: null };
		seasonInfoOpen = true;
		try {
			const season = await readSeason(`season=${number}`);
			if (seasonInfo?.number === number) seasonInfo = { number, info: season?.info ?? null };
		} catch {
			seasonInfoOpen = false;
		}
	}
	let linksOpen = $state(false);

	// W marks the hero's episode (ct/detail_hero.html's <kbd>W</kbd>), unless
	// typing, with a modifier, or while a dialog is open.
	function shortcut(event: KeyboardEvent) {
		if (event.key.toLowerCase() !== 'w' || event.ctrlKey || event.metaKey || event.altKey) return;
		const target = event.target as HTMLElement | null;
		if (target?.closest('input, textarea, select, [contenteditable="true"]')) return;
		if (document.querySelector('[role="dialog"]')) return;
		if (shell.action?.kind !== 'episode' || !heroEpisode || heroBusy) return;
		event.preventDefault();
		markHero();
	}
	const backHref = $derived(libraryHref(shell.media_type));

	function back(event: MouseEvent) {
		if (history.length > 1 && document.referrer.startsWith(location.origin)) {
			event.preventDefault();
			history.back();
		}
	}
</script>

<svelte:head>
	<title>{shell.title} · Floppy</title>
</svelte:head>

<svelte:window onkeydown={shortcut} />

<!-- The sections while they load: two rows, a heading and its posters each. -->
{#snippet waiting()}
	<div class="ct-detail-sections" aria-busy="true">
		{#each [0, 1] as row (row)}
			<div class="ct-row-skeleton" aria-hidden="true">
				<span></span>
				<div>
					{#each { length: 12 } as _, i (i)}<span></span>{/each}
				</div>
			</div>
		{/each}
	</div>
{/snippet}

{#if playing}
	<!-- Loaded on first play: kept out of the page's first load (bundle budget). -->
	{#await import('#lib/details/TrailerPlayer.svelte') then player}
		<player.default bind:key={playing} />
	{/await}
{/if}

<Dialog bind:open={linksOpen} title={dt.links} sheet>
	{#each shell.links.filter((section) => section.links.length) as section (section.title)}
		<div class="ct-links-section">
			<div class="ct-links-title">{section.title}</div>
			<div class="ct-links">
				{#each section.links as link (link.url)}
					<a class="ct-link-chip" href={link.url} target="_blank" rel="noreferrer">
						<span class="ct-link-chip__badge">
							{#if link.logo}<img src={link.logo} alt="" />{:else}{link.fallback}{/if}
						</span>
						{link.label}
					</a>
				{/each}
			</div>
		</div>
	{/each}
</Dialog>

<Dialog bind:open={seasonInfoOpen} title={seasonTitle} closeLabel={t.close} wide hideTitle sheet>
	{#if seasonInfo?.info}
		{@const info = seasonInfo.info}
		{#await import('#lib/details/SeasonInfo.svelte') then view}
			<view.default {info} title={seasonTitle} />
		{/await}
	{:else}
		<div class="ct-sections-skeleton"></div>
	{/if}
</Dialog>

<main class="ct-detail" data-poster-accent-scope use:lazyAccent={shell.poster}>
	{#if backdrop}
		<div class="ct-detail-backdrop" aria-hidden="true">
			<img class="ct-fade-img is-plain" src={backdrop} alt="" decoding="async" fetchpriority="high" use:fadeIn />
		</div>
	{/if}
	<div class="mx-auto max-w-[1920px] px-4 md:px-8">
		<a class="ct-detail-back ct-glass-control" href={backHref} onclick={back} aria-label={t.back}>
			<ChevronLeft class="size-5" aria-hidden="true" />
		</a>

		<div class="ct-detail-hero ct-title-hero">
			<div class="ct-detail-poster">
				{#if basePoster && shell.poster === brokenPoster}
					{#await import('#lib/details/ArtBlank.svelte') then { default: ArtBlank }}
						<ArtBlank type={shell.media_type} label={shell.title} />
					{/await}
				{:else}
					<div class="ct-detail-art">
						{#if basePoster}
							<img
								alt={shell.title}
								class="ct-fade-img"
								src={shell.poster}
								srcset={shell.poster_srcset || undefined}
								sizes={shell.poster_srcset ? '(min-width: 768px) 360px, 200px' : undefined}
								width="500"
								height="750"
								decoding="async"
								fetchpriority="high"
								use:fadeIn={() => (brokenPoster = shell.poster)}
							/>
						{/if}
						{#if overPoster}
							<img
								alt={basePoster ? '' : shell.title}
								class={['ct-fade-img', basePoster && 'is-plain']}
								src={overPoster}
								width="1000"
								height="1426"
								decoding="async"
								fetchpriority="high"
								use:fadeIn={() => (brokenFanart = overPoster ?? '')}
							/>
						{/if}
					</div>
				{/if}
				{#if sections?.plays.length}
					<!-- The watched badge and its history panel: loaded with the sections. -->
					{#await import('#lib/details/HistoryPanel.svelte') then { default: HistoryPanel }}
						<HistoryPanel
							plays={sections.plays}
							historyUrl={sections.history_url}
							deletePath={`/api/v1/media/${shell.media_type}/${shell.source}/${shell.media_id}/history/`}
							onchange={refresh}
						/>
					{/await}
				{/if}
			</div>
			<div class="ct-detail-identity">
				<!-- The text shows until fanart.tv's logo has loaded, in the space the logo takes. -->
				<h1
					class={[
						'ct-detail-title',
						(titleLogo || data.shell.art_pending) && 'is-logo-size',
						titleLogo && 'has-logo',
						titleLogo && titleLogo === logoShown && 'is-logo-shown'
					]}
				>
					<span class="ct-detail-title__text">{shell.title}</span>
					{#if titleLogo}
						<img
							alt=""
							aria-hidden="true"
							class="ct-detail-title__logo ct-fade-img is-plain"
							src={titleLogo}
							width="800"
							height="310"
							decoding="async"
							onload={() => (logoShown = titleLogo ?? '')}
							use:fadeIn={() => (logoBroken = titleLogo ?? '')}
						/>
					{/if}
				</h1>
				<p class="ct-detail-meta">
					<span>{shell.meta.type_label}</span>
					{#if shell.meta.genres.length}<span>{shell.meta.genres.join(', ')}</span>{/if}
					{#if shell.meta.year}<span>{shell.meta.year}</span>{/if}
					{#if shell.meta.runtime}<span>{shell.meta.runtime}</span>{/if}
					{#if shell.meta.certification}<span>{shell.meta.certification}</span>{/if}
					{#if shell.meta.seasons}<span>{dt.seasonsCount(shell.meta.seasons)}</span>{/if}
					{#if shell.episode_ordering_url}
						<span>
							<a class="ct-meta-link" href={detailHref(shell.episode_ordering_url)}>{dt.episodeOrdering}</a>
						</span>
					{/if}
					{#if shell.fix_match_url && !shell.tracking}
						<span><a class="ct-meta-link" href={detailHref(shell.fix_match_url)}>{dt.fixMatch}</a></span>
					{/if}
					{#snippet line(text: string)}
						{#if shell.meta.sessions_query}
							<span>
								<button
									type="button"
									class="ct-meta-link"
									onclick={() => (lazy = { query: shell.meta.sessions_query! })}
								>
									{text}
								</button>
							</span>
						{:else}
							<span>{text}</span>
						{/if}
					{/snippet}
					{#if shell.meta.percent}{@render line(dt.percentWatched(shell.meta.percent))}{/if}
					{#if shell.meta.series}<span>{shell.meta.series}</span>{/if}
					{#if shell.meta.progress}{@render line(shell.meta.progress)}{/if}
					{#if shell.meta.dates}<span>{shell.meta.dates}</span>{/if}
				</p>
				{#if shell.scores.length || shell.tracking?.score_url}
					<div class="ct-detail-chips">
						{#each shell.scores as score (score.key)}
							{@const kind = shell.graphs.find((graph) => graph === score.key) as
								'provider' | 'trakt' | 'imdb' | undefined}
							{#snippet chip()}
								<span class="ct-score__badge" aria-hidden="true">
									{#if score.logo}<img src={score.logo} alt="" width="14" height="14" />{:else}{score.short}{/if}
								</span>
								<span class="sr-only">{score.label}</span>
								<span class="ct-score__rating">{score.rating}</span>
								{#if score.count !== null}<span class="ct-score__count">{dt.votes(score.count)}</span>{/if}
							{/snippet}
							{#if kind}
								<button
									type="button"
									class="ct-score"
									title="{score.label} ratings graph"
									onclick={() =>
										(lazy = {
											graph: {
												kind,
												url: `/api/v1/details/${shell.media_type}/${shell.source}/${encodeURIComponent(shell.media_id)}/graphs/`
											}
										})}
								>
									{@render chip()}
								</button>
							{:else}
								<span class="ct-score" title={score.label}>{@render chip()}</span>
							{/if}
						{/each}
						{#if shell.tracking?.score_url}
							{#await import('#lib/details/RatingChip.svelte')}
								<!-- Its menu loads after first paint (bundle budget): the chip holds its place. -->
								<span class="ct-score ct-rating-chip" aria-hidden="true">
									<span class="ct-rating-chip__star"></span>
									{#if shell.tracking.score !== null}<span class="ct-score__rating">{shell.tracking.score}</span>{/if}
									<span class="ct-score__count">{shell.tracking.score === null ? dt.addRating : dt.editRating}</span>
								</span>
							{:then { default: RatingChip }}
								<RatingChip
									score={shell.tracking.score}
									url={shell.tracking.score_url!}
									max={shell.tracking.scale_max}
								/>
							{/await}
						{/if}
					</div>
				{/if}

				{#if watchOn && (watchOn.subscription.length || watchOn.rent_buy.length)}
					<!-- Where to watch (Trakt's): a tile per service, between the ratings and the synopsis. -->
					<aside class="ct-where" aria-labelledby="ct-where-title">
						<h2 class="ct-where__title" id="ct-where-title">
							<button type="button" onclick={() => (watchOpen = true)}>
								{dt.watchOn}<ChevronRight class="size-5" aria-hidden="true" />
							</button>
						</h2>
						<ul class="ct-where__tiles">
							{#each watchChips.slice(0, 3) as chip (chip.name)}
								<li>
									<svelte:element
										this={chip.url ? 'a' : 'span'}
										class="ct-where__tile"
										href={chip.url}
										target={chip.url ? '_blank' : undefined}
										rel={chip.url ? 'noopener noreferrer' : undefined}
									>
										{#if chip.image}
											<img src={chip.image} alt="" width="28" height="28" loading="lazy" decoding="async" />
										{/if}
										<span class="ct-where__text">
											<span class="ct-where__name">{chip.name}</span>
											<span class="ct-where__offer">{chip.offer}</span>
										</span>
									</svelte:element>
								</li>
							{/each}
							{#if watchChips.length > 3}
								<li>
									<button
										type="button"
										class="ct-where__tile ct-where__more"
										aria-label={dt.allServices(watchChips.length)}
										onclick={() => (watchOpen = true)}
									>
										+{watchChips.length - 3}
									</button>
								</li>
							{/if}
						</ul>
						{#if watchOn.listed_by === 'streaming_availability' || watchOn.link}
							<!-- Each list's credit: Streaming Availability's terms ask for it, TMDB's for JustWatch. -->
							<p class="ct-where__via">
								{dt.via}
								{#if watchOn.listed_by === 'streaming_availability'}
									<a href="https://www.movieofthenight.com/about/api" target="_blank" rel="noopener noreferrer">
										{dt.streamingAvailability}
									</a>{#if watchOn.link}{' · '}{/if}
								{/if}
								{#if watchOn.link}
									<a href={watchOn.link} target="_blank" rel="noopener noreferrer">{dt.justWatch}</a>
								{/if}
							</p>
						{/if}
					</aside>
				{/if}

				{#if shell.synopsis}
					<p class={['ct-detail-synopsis', !synopsisOpen && 'is-clamped']} use:measureClamp>
						{shell.synopsis}
					</p>
					{#if synopsisOpen || synopsisClipped}
						<button type="button" class="ct-detail-more" onclick={() => (synopsisOpen = !synopsisOpen)}>
							{synopsisOpen ? dt.showLess : dt.readMore}
						</button>
					{/if}
				{/if}

				<div class="ct-detail-actions">
					{#if shell.action?.kind === 'mark'}
						<form method="post" action="/media_save" class="contents" onsubmit={markMovie}>
							<input type="hidden" name="csrfmiddlewaretoken" value="" />
							<input type="hidden" name="media_id" value={shell.media_id} />
							<input type="hidden" name="source" value={shell.source} />
							<input type="hidden" name="media_type" value={shell.media_type} />
							<input type="hidden" name="status" value="Completed" />
							<input type="hidden" name="save_as_new_entry" value="1" />
							<input type="hidden" name="next" value={page.url.pathname + page.url.search} />
							<input type="hidden" name="end_date" value="" />
							<button type="submit" class="ct-btn-primary" disabled={movieBusy || !hydrated}>
								<Check class="size-5" aria-hidden="true" />
								<span>{dt.markAsWatched}</span>
							</button>
						</form>
					{:else if shell.action?.kind === 'watched'}
						<!-- The track dialog, which logs another play or edits this one. -->
						<button type="button" class="ct-btn-primary is-watched" onclick={trackTitle}>
							<Check class="size-5" aria-hidden="true" />
							<span>{dt.watched}</span>
						</button>
					{:else if shell.action?.kind === 'completed' || (heroDone?.for === shell && !heroEpisode)}
						<span class="ct-btn-primary is-watched">
							<Check class="size-5" aria-hidden="true" />
							<span>{dt.watched}</span>
						</span>
					{:else if heroEpisode}
						<button type="button" class="ct-btn-primary" disabled={heroBusy} onclick={markHero}>
							<Check class="size-5" aria-hidden="true" />
							<span>{dt.markEpisode(heroEpisode.season_number, heroEpisode.episode_number)}</span>
							<kbd class="ct-btn-kbd" aria-hidden="true">W</kbd>
						</button>
					{/if}
					{#snippet trailerButton()}
						{#if trailerList.length}
							<button type="button" class="ct-btn-quiet" onclick={() => (playing = trailerList[0].key)}>
								<Play class="size-4" aria-hidden="true" />
								<span>{dt.trailer}</span>
							</button>
						{/if}
					{/snippet}
					{#if shell.tracking}
						{@const tracking = shell.tracking}
						<!-- Its menus load after first paint (bundle budget): the buttons hold their places. -->
						{#await import('#lib/details/HeroActions.svelte')}
							<span class="ct-btn-quiet ct-status-trigger" aria-hidden="true">
								{tracking.statuses.find((entry) => entry.value === tracking.status)?.label ?? dt.addToTracker}
							</span>
							{@render trailerButton()}
							{#if tracking.lists_url}<span class="ct-btn-quiet ct-btn-icon" aria-hidden="true"></span>{/if}
							<span class="ct-btn-quiet ct-btn-icon" aria-hidden="true"></span>
						{:then { default: HeroActions }}
							<HeroActions
								middle={trailerButton}
								{tracking}
								target={{ mediaType: shell.media_type, source: shell.source, mediaId: shell.media_id }}
								hasLinks={shell.links.some((section) => section.links.length)}
								fixMatchUrl={shell.fix_match_url}
								onlinks={() => (linksOpen = true)}
								onchanged={refresh}
							/>
						{/await}
					{:else if !shell.public}
						<button
							type="button"
							class="ct-btn-quiet"
							title={dt.trackTitle}
							onclick={trackTitle}
							onpointerenter={preloadTrack}
						>
							<SlidersHorizontal class="size-4" aria-hidden="true" />
							<span>{t.track}</span>
						</button>
					{/if}
					{#if !shell.tracking}{@render trailerButton()}{/if}
					{#if !shell.tracking && shell.links.some((section) => section.links.length)}
						<button
							type="button"
							class="ct-btn-quiet ct-btn-icon"
							aria-label={dt.links}
							title={dt.links}
							onclick={() => (linksOpen = true)}
						>
							<Link class="size-4" aria-hidden="true" />
						</button>
					{/if}
					{#if heroProblem}
						<p class="ct-detail-problem" role="alert">
							{heroProblem === 'unavailable' ? t.checkUnavailable : t.checkFailed}
						</p>
					{/if}
				</div>
			</div>
		</div>

		{#if sections === undefined}
			{@render waiting()}
		{:else if sections === null}
			<p class="rounded-ct-md bg-surface px-4 py-10 text-center text-muted" role="status">
				{dt.sectionsFailed}
			</p>
		{:else}
			<!-- Loaded with the sections: the page's first load is the hero alone (bundle budget). -->
			{#await import('#lib/details/Sections.svelte')}
				{@render waiting()}
			{:then view}
				<view.default
					{sections}
					mediaType={shell.media_type}
					source={shell.source}
					mediaId={shell.media_id}
					{current}
					trailers={trailerList}
					trackTime={shell.track_time}
					statuses={shell.tracking?.statuses ?? []}
					onpick={pickSeason}
					onmore={showMore}
					onsaved={refresh}
					oninfo={openSeasonInfo}
					onplay={(key: string) => (playing = key)}
				/>
			{/await}
		{/if}
	</div>
</main>

{#if watchOn && (watchOpen || watchChips.length > 3)}
	{#await import('#lib/details/WatchPanel.svelte') then { default: WatchPanel }}
		<WatchPanel bind:open={watchOpen} {watchOn} />
	{/await}
{/if}
{#if lazy}
	{#await import('#lib/details/HeroLazy.svelte') then { default: HeroLazy }}
		<HeroLazy {...lazy} onclose={() => (lazy = null)} />
	{/await}
{/if}
