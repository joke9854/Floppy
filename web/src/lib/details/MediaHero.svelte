<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/styles/cards.css';
	import '#lib/details/details.css';
	import './media.css';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import type { Snippet } from 'svelte';
	import { invalidateAll } from '$app/navigation';
	import type { components } from '#lib/api/client.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import { lazyAccent } from '#lib/media/lazyAccent.ts';
	import { libraryHref } from '#lib/shell/nav.ts';
	import { t } from '#lib/strings.ts';
	import type { TrackTarget } from '#lib/track/open.svelte.ts';
	import Dialog from '#lib/ui/LazyDialog.svelte';
	import ArtBlank from './ArtBlank.svelte';
	import { dt } from './strings.ts';
	import { activityLine, type MediaActivity, type MediaLinkSection } from './media.ts';

	/**
	 * The hero of the music and podcast pages (P4-L2), in the titles' layout:
	 * art, title, the activity line, the scores with your rating, then the
	 * status menu, "+" (custom lists) and ⋯ (links, tags, history, sync, delete
	 * all plays). Square art for music, a show's cover for podcasts.
	 */
	let {
		title,
		image,
		kind,
		backType,
		byline,
		meta = [],
		activity,
		scores = [],
		tracking,
		track,
		links,
		children
	}: {
		title: string;
		image: string;
		kind: string;
		backType: 'music' | 'podcast';
		/** Beside the kind: an album's artists, as links. */
		byline?: Snippet;
		meta?: string[];
		activity: MediaActivity | null;
		scores?: components['schemas']['DetailScore'][];
		tracking: components['schemas']['DetailTracking'] | null;
		/** Absent: no Edit details (a podcast show with no uuid, P4-P7). */
		track?: TrackTarget;
		links: MediaLinkSection[];
		children?: Snippet;
	} = $props();

	let linksOpen = $state(false);
	let sessionsOpen = $state(false);
	let broken = $state('');

	function back(event: MouseEvent) {
		if (history.length > 1 && document.referrer.startsWith(location.origin)) {
			event.preventDefault();
			history.back();
		}
	}

	const line = $derived(activityLine(activity));
	const linkSections = $derived(links.filter((section) => section.links.length));
</script>

<Dialog bind:open={linksOpen} title={dt.links} sheet>
	{#each linkSections as section (section.title)}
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

<a class="ct-detail-back ct-glass-control" href={libraryHref(backType)} onclick={back} aria-label={t.back}>
	<ChevronLeft class="size-5" aria-hidden="true" />
</a>

<div class="ct-detail-hero ct-media-hero" use:lazyAccent={image}>
	<div class="ct-detail-poster ct-media-art">
		{#if image && image !== broken}
			<img
				alt={title}
				class="ct-fade-img"
				src={image}
				width="500"
				height="500"
				decoding="async"
				fetchpriority="high"
				use:fadeIn={() => (broken = image)}
			/>
		{:else}
			<ArtBlank type={backType} label={title} />
		{/if}
	</div>
	<div class="ct-detail-identity">
		<h1 class="ct-detail-title">{title}</h1>
		<p class="ct-detail-meta">
			<span>{kind}</span>
			{@render byline?.()}
			{#each meta as part (part)}<span>{part}</span>{/each}
		</p>
		{#if line}
			<p class="ct-media-activity">
				{#if activity?.sessions_query}
					<button type="button" class="ct-meta-link" onclick={() => (sessionsOpen = true)}>{line}</button>
				{:else}
					{line}
				{/if}
			</p>
		{/if}
		{#if scores.length || tracking?.score_url}
			<div class="ct-detail-chips">
				{#each scores as score (score.key)}
					<span class="ct-score" title={score.label}>
						<span class="ct-score__badge" aria-hidden="true">
							{#if score.logo}<img src={score.logo} alt="" width="14" height="14" />{:else}{score.short}{/if}
						</span>
						<span class="sr-only">{score.label}</span>
						<span class="ct-score__rating">{score.rating}</span>
						{#if score.count !== null}<span class="ct-score__count">{dt.votes(score.count)}</span>{/if}
					</span>
				{/each}
				{#if tracking?.score_url}
					{@const url = tracking.score_url}
					{#await import('./RatingChip.svelte')}
						<!-- Its menu loads after first paint (bundle budget): the chip holds its place. -->
						<span class="ct-score ct-rating-chip" aria-hidden="true">
							<span class="ct-rating-chip__star"></span>
							{#if tracking.score !== null}<span class="ct-score__rating">{tracking.score}</span>{/if}
							<span class="ct-score__count">{tracking.score === null ? dt.addRating : dt.editRating}</span>
						</span>
					{:then { default: RatingChip }}
						<RatingChip score={tracking.score} {url} max={tracking.scale_max} />
					{/await}
				{/if}
			</div>
		{/if}

		<div class="ct-detail-actions">
			{#if tracking}
				{#await import('./HeroActions.svelte')}
					<span class="ct-btn-quiet ct-status-trigger" aria-hidden="true">
						{tracking.statuses.find((entry) => entry.value === tracking.status)?.label ?? dt.addToTracker}
					</span>
					{#if tracking.lists_url}<span class="ct-btn-quiet ct-btn-icon" aria-hidden="true"></span>{/if}
					<span class="ct-btn-quiet ct-btn-icon" aria-hidden="true"></span>
				{:then { default: HeroActions }}
					<HeroActions
						{tracking}
						target={track}
						hasLinks={linkSections.length > 0}
						fixMatchUrl=""
						onlinks={() => (linksOpen = true)}
						onchanged={() => invalidateAll()}
					/>
				{/await}
			{/if}
		</div>

		{@render children?.()}
	</div>
</div>

{#if sessionsOpen && activity?.sessions_query}
	{#await import('./HeroLazy.svelte') then { default: HeroLazy }}
		<HeroLazy query={activity.sessions_query} onclose={() => (sessionsOpen = false)} />
	{/await}
{/if}
