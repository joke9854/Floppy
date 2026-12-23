<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/styles/cards.css';
	import '#lib/details/details.css';
	import '#lib/details/pages.css';
	import Check from '@lucide/svelte/icons/check';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import EyeOff from '@lucide/svelte/icons/eye-off';
	import History from '@lucide/svelte/icons/history';
	import Plus from '@lucide/svelte/icons/plus';
	import SlidersHorizontal from '@lucide/svelte/icons/sliders-horizontal';
	import { invalidateAll } from '$app/navigation';
	import { detailLink } from '#lib/details/link.ts';
	import Row from '#lib/home/Row.svelte';
	import { lazyAccent } from '#lib/media/lazyAccent.ts';
	import { markWatched, type CheckOutcome, type Click } from '#lib/home/check.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import { t } from '#lib/strings.ts';
	import { dt } from '#lib/details/strings.ts';
	import { page } from '$app/state';
	import { openActivity, openTrack, preloadTrack } from '#lib/track/open.svelte.ts';
	import type { PageProps } from './$types';

	/**
	 * The episode page (episode_details.html, CineTrack): the crumbs back to
	 * the show and season, the still (blurred until watched when the user
	 * hides spoilers), title, season and episode, runtime and air date, the
	 * scores, Mark as watched in one click, the overview, then the season's
	 * episodes, the guest stars and the key crew. Beside Mark as watched: the
	 * track dialog, "+" (custom lists) and the activity history; the rating
	 * sits with the scores once the episode has a play.
	 */
	let { data }: PageProps = $props();
	const episode = $derived(data.episode);

	let revealed = $state(false);
	let overviewShown = $state(false);
	let busy = $state(false);
	let problem = $state<Exclude<CheckOutcome, 'saved'> | null>(null);
	let pending: Click | null = null;

	async function mark() {
		if (!episode.check || busy) return;
		busy = true;
		problem = null;
		pending ??= { id: crypto.randomUUID(), at: new Date() };
		const outcome = await markWatched(episode.check, pending, episode.track_time);
		busy = false;
		if (outcome === 'saved') {
			pending = null;
			await invalidateAll();
		} else {
			problem = outcome;
		}
	}

	function trackEpisode() {
		openTrack({
			mediaType: 'episode',
			source: page.params.source ?? '',
			mediaId: page.params.id ?? '',
			season: Number(page.params.season),
			episode: Number(page.params.episode)
		});
	}

	function showHistory() {
		openActivity({
			mediaType: 'episode',
			source: page.params.source ?? '',
			mediaId: page.params.id ?? '',
			season: Number(page.params.season),
			episode: Number(page.params.episode)
		});
	}

	let listsUrl = $state<string | null>(null);

	// The season strip opens on this episode (as the Django page's strip),
	// scrolled within itself: scrollIntoView would move the page too.
	let strip = $state<HTMLDivElement>();
	$effect(() => {
		const row = strip;
		if (!row || !episode.episodes.length) return;
		const card = row.querySelector<HTMLElement>('[aria-current="page"]');
		if (!card) return;
		const left = card.offsetLeft - row.offsetLeft - (row.clientWidth - card.offsetWidth) / 2;
		row.scrollLeft = Math.max(0, left);
	});

	const blurred = $derived(episode.blurred && !revealed);
	const hideOverview = $derived(episode.overview_hidden && !overviewShown);
</script>

<svelte:head>
	<title>{episode.title} · {episode.show_title} · Floppy</title>
</svelte:head>

<main class="ct-detail" data-poster-accent-scope use:lazyAccent={episode.poster}>
	{#if episode.backdrop}
		<div class="ct-detail-backdrop" aria-hidden="true">
			<img class="ct-fade-img is-plain" src={episode.backdrop} alt="" decoding="async" use:fadeIn />
		</div>
	{/if}
	<div class="mx-auto max-w-[1920px] px-4 md:px-8">
		<nav class="ct-detail-crumbs" aria-label={dt.breadcrumb}>
			{#if episode.season_url}
				<a class="ct-detail-back ct-glass-control" {...detailLink(episode.season_url)} aria-label={dt.backToSeason}>
					<ChevronLeft class="size-5" aria-hidden="true" />
				</a>
			{/if}
			{#if episode.show_url}
				<a {...detailLink(episode.show_url)}>{episode.show_title}</a>
				<ChevronRight class="size-3.5" aria-hidden="true" />
			{/if}
			{#if episode.season_url}<a {...detailLink(episode.season_url)}>{episode.season_title}</a>{/if}
		</nav>

		<div class="ct-detail-hero ct-detail-hero--episode">
			<div class="ct-detail-poster">
				<img
					alt={episode.title}
					class={['ct-fade-img', blurred && 'is-blurred']}
					src={episode.still}
					width="1280"
					height="720"
					decoding="async"
					fetchpriority="high"
					use:fadeIn
				/>
				{#if blurred}
					<div class="ct-spoiler">
						<EyeOff class="size-6" aria-hidden="true" />
						<span>{dt.hiddenUntilWatched}</span>
						<button type="button" class="ct-spoiler__reveal" onclick={() => (revealed = true)}>{dt.reveal}</button>
					</div>
				{/if}
			</div>
			<div class="ct-detail-identity">
				<h1 class="ct-detail-title">{episode.title}</h1>
				<p class="ct-detail-meta">
					<span>{dt.seasonEpisode(episode.season_number, episode.display_number)}</span>
					{#if episode.runtime}<span>{episode.runtime}</span>{/if}
					{#if episode.aired}<span>{dt.aired(episode.aired)}</span>{/if}
				</p>
				{#if episode.scores.length || episode.tracking?.score_url}
					<div class="ct-detail-chips">
						{#each episode.scores as score (score.key)}
							<span class="ct-score" title={score.label}>
								<span class="ct-score__badge" aria-hidden="true">
									{#if score.logo}<img src={score.logo} alt="" width="14" height="14" />{:else}{score.short}{/if}
								</span>
								<span class="sr-only">{score.label}</span>
								<span class="ct-score__rating">{score.rating}</span>
								{#if score.count !== null}<span class="ct-score__count">{dt.votes(score.count)}</span>{/if}
							</span>
						{/each}
						{#if episode.tracking?.score_url}
							{#await import('#lib/details/RatingChip.svelte')}
								<!-- Its menu loads after first paint (bundle budget): the chip holds its place. -->
								<span class="ct-score ct-rating-chip" aria-hidden="true">
									<span class="ct-rating-chip__star"></span>
									{#if episode.tracking.score !== null}<span class="ct-score__rating">
											{episode.tracking.score}
										</span>{/if}
									<span class="ct-score__count">{episode.tracking.score === null ? dt.addRating : dt.editRating}</span>
								</span>
							{:then { default: RatingChip }}
								<RatingChip
									score={episode.tracking.score}
									url={episode.tracking.score_url!}
									max={episode.tracking.scale_max}
								/>
							{/await}
						{/if}
					</div>
				{/if}

				<div class="ct-detail-actions">
					{#if episode.watched}
						<!-- The track dialog, which logs a rewatch or edits the play. -->
						<button type="button" class="ct-btn-primary is-watched" onclick={trackEpisode}>
							<Check class="size-5" aria-hidden="true" />
							<span>{dt.watched}</span>
						</button>
					{:else if episode.check}
						<button type="button" class="ct-btn-primary" disabled={busy} onclick={mark}>
							<Check class="size-5" aria-hidden="true" />
							<span>{dt.markAsWatched}</span>
						</button>
					{/if}
					{#if !episode.public}
						<button
							type="button"
							class="ct-btn-quiet"
							title={dt.trackTitle}
							onclick={trackEpisode}
							onpointerenter={preloadTrack}
						>
							<SlidersHorizontal class="size-4" aria-hidden="true" />
							<span>{t.track}</span>
						</button>
					{/if}
					{#if episode.tracking?.lists_url}
						{@const url = episode.tracking.lists_url}
						<button
							type="button"
							class="ct-btn-quiet ct-btn-icon"
							aria-label={dt.addToLists}
							title={dt.addToLists}
							onclick={() => (listsUrl = url)}
						>
							<Plus class="size-5" aria-hidden="true" />
						</button>
					{/if}
					{#if episode.tracking?.history}
						<button
							type="button"
							class="ct-btn-quiet ct-btn-icon"
							aria-label={dt.activityHistory}
							title={dt.activityHistory}
							onclick={showHistory}
							onpointerenter={preloadTrack}
						>
							<History class="size-5" aria-hidden="true" />
						</button>
					{/if}
					<span class="ct-ep-nav">
						{#if episode.previous_url}
							<a
								{...detailLink(episode.previous_url)}
								class="ct-btn-quiet ct-btn-icon"
								aria-label={dt.previousEpisode}
								title={dt.previousEpisode}
							>
								<ChevronLeft class="size-4" aria-hidden="true" />
							</a>
						{/if}
						{#if episode.next_url}
							<a
								{...detailLink(episode.next_url)}
								class="ct-btn-quiet ct-btn-icon"
								aria-label={dt.nextEpisode}
								title={dt.nextEpisode}
							>
								<ChevronRight class="size-4" aria-hidden="true" />
							</a>
						{/if}
					</span>
					{#if problem}
						<p class="ct-detail-problem" role="alert">
							{problem === 'unavailable' ? t.checkUnavailable : t.checkFailed}
						</p>
					{/if}
				</div>

				{#if episode.overview}
					{#if hideOverview}
						<p class="ct-spoiler-text">
							<EyeOff class="size-4" aria-hidden="true" />
							<span>{dt.overviewHidden}</span>
							<button type="button" class="ct-row-link" onclick={() => (overviewShown = true)}>{dt.reveal}</button>
						</p>
					{:else}
						<p class="ct-detail-synopsis">{episode.overview}</p>
					{/if}
				{/if}
			</div>
		</div>

		<div class="ct-detail-sections">
			{#if episode.episodes.length}
				<section aria-labelledby="ct-season-strip-title">
					<div class="ct-row-head">
						<h2 class="ct-row-title" id="ct-season-strip-title">
							{#if episode.season_url}<a {...detailLink(episode.season_url)}>
									{episode.season_title}
								</a>{:else}{episode.season_title}{/if}
						</h2>
						{#if episode.season_watched !== null}
							<span class="ct-row-detail">{dt.seasonWatched(episode.season_watched, episode.episodes.length)}</span>
						{/if}
					</div>
					<Row
						rowClass="ct-detail-rail ct-ep-strip"
						labelledby="ct-season-strip-title"
						art=".ct-ep-card__still"
						bind:scroller={strip}
					>
						{#each episode.episodes as row (row.episode_number)}
							<a class="ct-ep-card" {...detailLink(row.url ?? '')} aria-current={row.current ? 'page' : undefined}>
								<span class="ct-ep-card__still">
									<img
										alt=""
										class={['ct-fade-img', row.blurred && 'is-blurred']}
										src={row.still}
										width="300"
										height="169"
										loading="lazy"
										decoding="async"
										use:fadeIn
									/>
									{#if row.watched}
										<span class="ct-ep-card__badge" aria-label={dt.watched}><Check class="size-3.5" /></span>
									{/if}
								</span>
								<span class="ct-ep-card__title">{row.display_number}&ensp;{row.title}</span>
								<span class="ct-ep-card__sub">
									{row.current ? dt.thisEpisode : row.watched ? dt.watched : row.air_date || t.unknown}
								</span>
							</a>
						{/each}
					</Row>
				</section>
			{/if}

			{#if episode.guest_stars.length}
				<section aria-labelledby="ct-guests-title">
					<div class="ct-row-head">
						<h2 class="ct-row-title" id="ct-guests-title">{dt.guestStars}</h2>
					</div>
					<Row rowClass="ct-detail-rail" labelledby="ct-guests-title" art=".ct-person-frame">
						{#each episode.guest_stars as person, index (index)}
							{@const primary = person.role || person.name}
							<article class="ct-person-card">
								<svelte:element
									this={person.url ? 'a' : 'div'}
									class="ct-person-link"
									{...person.url ? detailLink(person.url) : {}}
								>
									<span class="ct-person-frame">
										{#if person.character_image || person.image}
											<img
												alt={primary}
												class="ct-fade-img"
												src={person.character_image || person.image}
												width="185"
												height="278"
												loading="lazy"
												decoding="async"
												use:fadeIn
											/>
										{/if}
									</span>
									<span class="ct-person-primary">{primary}</span>
									{#if person.role}<span class="ct-person-secondary">{person.name}</span>{/if}
								</svelte:element>
							</article>
						{/each}
					</Row>
				</section>
			{/if}

			{#if episode.crew.length}
				<section aria-labelledby="ct-crew-title">
					<div class="ct-row-head">
						<h2 class="ct-row-title" id="ct-crew-title">{dt.information}</h2>
					</div>
					<dl class="ct-info-grid">
						{#each episode.crew as member, index (index)}
							<div>
								<dt>{member.label}</dt>
								<dd>
									{#if member.url}<a {...detailLink(member.url)}>{member.name}</a>{:else}{member.name}{/if}
								</dd>
							</div>
						{/each}
					</dl>
				</section>
			{/if}
		</div>
	</div>
</main>

{#if listsUrl !== null}
	{#await import('#lib/discover/ListsDialog.svelte') then { default: ListsDialog }}
		<ListsDialog bind:url={listsUrl} />
	{/await}
{/if}
