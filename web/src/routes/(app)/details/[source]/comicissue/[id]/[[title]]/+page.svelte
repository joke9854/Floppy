<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/styles/cards.css';
	import '#lib/details/details.css';
	import '#lib/details/pages.css';
	import Check from '@lucide/svelte/icons/check';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import History from '@lucide/svelte/icons/history';
	import Plus from '@lucide/svelte/icons/plus';
	import Owned from '#lib/details/Owned.svelte';
	import { detailLink } from '#lib/details/link.ts';
	import { lazyAccent } from '#lib/media/lazyAccent.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import { dt } from '#lib/details/strings.ts';
	import { openActivity, openCollection, openTrack, preloadTrack } from '#lib/track/open.svelte.ts';
	import type { PageProps } from './$types';

	/**
	 * The comic issue page (comic_issue_details.html), laid out like the
	 * episode page: the cover, the volume's name back to its page, the issue
	 * number and cover date (and how many times it was read), the rating once
	 * it is tracked, Mark Read (the Track dialog, as on the Django page), "+"
	 * (custom lists) and the activity history, the synopsis, then the Details,
	 * Authors and Collection sections in the user's detail layout order. A
	 * public view (signed out, or ?public_view=1) has no actions.
	 */
	let { data }: PageProps = $props();
	const issue = $derived(data.issue);
	const target = $derived({ mediaType: issue.media_type, source: issue.source, mediaId: issue.media_id });

	const MARK_READ = 'Mark Read';
	const NO_COLLECTION = 'No collection data available';
	const readTimes = (count: number) => `Read ${count} ${count === 1 ? 'time' : 'times'}`;

	let listsUrl = $state<string | null>(null);
	let synopsisOpen = $state(false);
	let synopsisClipped = $state(false);

	function measureClamp(node: HTMLElement) {
		const check = () => (synopsisClipped = node.scrollHeight > node.clientHeight + 1);
		const observer = new ResizeObserver(check);
		observer.observe(node);
		check();
		return { destroy: () => observer.disconnect() };
	}
</script>

<svelte:head>
	<title>{issue.title} · Floppy</title>
</svelte:head>

<main class="ct-detail" data-poster-accent-scope use:lazyAccent={issue.cover}>
	<div class="mx-auto max-w-[1920px] px-4 md:px-8">
		{#if issue.volume_url}
			<nav class="ct-detail-crumbs" aria-label={dt.breadcrumb}>
				<a class="ct-detail-back ct-glass-control" {...detailLink(issue.volume_url)} aria-label="Back to volume">
					<ChevronLeft class="size-5" aria-hidden="true" />
				</a>
				<a {...detailLink(issue.volume_url)}>{issue.volume_name}</a>
			</nav>
		{/if}

		<div class="ct-detail-hero ct-issue-hero">
			<div class="ct-detail-poster">
				<img
					alt={issue.title}
					class="ct-fade-img"
					src={issue.cover}
					width="500"
					height="750"
					decoding="async"
					fetchpriority="high"
					use:fadeIn
				/>
			</div>
			<div class="ct-detail-identity">
				<h1 class="ct-detail-title">
					{#if issue.volume_url}
						<a {...detailLink(issue.volume_url)}>{issue.volume_name}</a>
					{:else}
						{issue.volume_name || issue.title}
					{/if}
				</h1>
				<p class="ct-detail-meta">
					{#if issue.issue_number}<span>{dt.issueNumber(issue.issue_number)}</span>{/if}
					{#if issue.cover_date}<span>{issue.cover_date}</span>{/if}
					{#if issue.read_count}<span>{readTimes(issue.read_count)}</span>{/if}
				</p>
				{#if issue.tracking?.score_url}
					<div class="ct-detail-chips">
						{#await import('#lib/details/RatingChip.svelte')}
							<!-- Its menu loads after first paint (bundle budget): the chip holds its place. -->
							<span class="ct-score ct-rating-chip" aria-hidden="true">
								<span class="ct-rating-chip__star"></span>
								{#if issue.tracking.score !== null}<span class="ct-score__rating">{issue.tracking.score}</span>{/if}
								<span class="ct-score__count">{issue.tracking.score === null ? dt.addRating : dt.editRating}</span>
							</span>
						{:then { default: RatingChip }}
							<RatingChip score={issue.tracking.score} url={issue.tracking.score_url!} max={issue.tracking.scale_max} />
						{/await}
					</div>
				{/if}

				{#if issue.tracking}
					{@const lists = issue.tracking.lists_url}
					<div class="ct-detail-actions">
						<!-- As on the Django page, the button opens the Track dialog. -->
						<button
							type="button"
							class={['ct-btn-primary', issue.read && 'is-watched']}
							title={dt.trackTitle}
							onclick={() => openTrack(target)}
							onpointerenter={preloadTrack}
						>
							<Check class="size-5" aria-hidden="true" />
							<span>{issue.read ? dt.issueRead : MARK_READ}</span>
						</button>
						{#if lists}
							<button
								type="button"
								class="ct-btn-quiet ct-btn-icon"
								aria-label={dt.addToLists}
								title={dt.addToLists}
								onclick={() => (listsUrl = lists)}
							>
								<Plus class="size-5" aria-hidden="true" />
							</button>
						{/if}
						<button
							type="button"
							class="ct-btn-quiet ct-btn-icon"
							aria-label={dt.activityHistory}
							title={dt.activityHistory}
							onclick={() => openActivity(target)}
							onpointerenter={preloadTrack}
						>
							<History class="size-5" aria-hidden="true" />
						</button>
					</div>
				{/if}

				{#if issue.synopsis}
					<p class={['ct-detail-synopsis', !synopsisOpen && 'is-clamped']} use:measureClamp>{issue.synopsis}</p>
					{#if synopsisOpen || synopsisClipped}
						<button type="button" class="ct-detail-more" onclick={() => (synopsisOpen = !synopsisOpen)}>
							{synopsisOpen ? dt.showLess : dt.readMore}
						</button>
					{/if}
				{/if}
			</div>
		</div>

		<div class="ct-detail-sections">
			{#each issue.sections as key (key)}
				{#if key === 'details' && issue.info.length}
					<section aria-labelledby="ct-info-title">
						<div class="ct-row-head">
							<h2 class="ct-row-title" id="ct-info-title">{dt.information}</h2>
						</div>
						<dl class="ct-info-grid">
							{#each issue.info as row (row.label)}
								<div>
									<dt>{row.label}</dt>
									<dd>{row.value}</dd>
								</div>
							{/each}
						</dl>
					</section>
				{:else if key === 'authors' && issue.authors.length}
					<section aria-labelledby="ct-authors-title">
						<div class="ct-row-head">
							<h2 class="ct-row-title" id="ct-authors-title">
								{issue.authors.length === 1 ? dt.author : dt.authors}
							</h2>
						</div>
						<p class="ct-info-links">
							{#each issue.authors as author, index (index)}
								{#if author.url}<a {...detailLink(author.url)}>{author.name}</a>{:else}<span>{author.name}</span>{/if}
							{/each}
						</p>
					</section>
				{:else if key === 'collection' && issue.collection}
					<div>
						<Owned collection={issue.collection} onadd={() => openCollection(target)} />
						{#if !issue.collection.entries.length}
							<p class="ct-issue-empty">{NO_COLLECTION}</p>
						{/if}
					</div>
				{/if}
			{/each}
		</div>
	</div>
</main>

{#if listsUrl !== null}
	{#await import('#lib/discover/ListsDialog.svelte') then { default: ListsDialog }}
		<ListsDialog bind:url={listsUrl} />
	{/await}
{/if}

<style>
	/* No crumbs or backdrop above it on a phone: the episode page's top room. */
	@media (max-width: 767px) {
		.ct-issue-hero {
			padding-top: 28px;
		}
	}

	.ct-issue-hero .ct-detail-title a {
		color: inherit;
		text-decoration: none;
	}

	.ct-issue-hero .ct-detail-title a:hover {
		color: var(--color-link-hover, var(--color-link));
	}

	.ct-issue-empty {
		color: var(--color-text-muted);
		font-size: 14px;
	}
</style>
