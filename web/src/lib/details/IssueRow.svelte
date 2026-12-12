<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import History from '@lucide/svelte/icons/history';
	import Plus from '@lucide/svelte/icons/plus';
	import { fadeIn } from '#lib/media/fade.ts';
	import { openActivity, openTrack } from '#lib/track/open.svelte.ts';
	import { dt } from '#lib/details/strings.ts';
	import type { DetailIssue } from './api.ts';
	import { detailLink } from './link.ts';

	/**
	 * One issue of a comic volume (issue_row.html): cover, number, title and
	 * cover date, a Read mark and a history button that open its activity
	 * history (on phones only the mark, like an episode's Watched line), and a
	 * Track button (the Track dialog saves it and the page reloads its data).
	 * The row opens the issue's Django page.
	 */
	// readonly: a public view (P4-P8), no Track button.
	let { issue, readonly = false }: { issue: DetailIssue; readonly?: boolean } = $props();

	const heading = $derived(issue.title || dt.unknownIssue);

	function showHistory() {
		openActivity({ mediaType: issue.media_type, source: issue.source, mediaId: issue.media_id });
	}
</script>

<article class="ct-ep-row ct-issue-row">
	<div class="ct-issue-cover">
		{#if issue.image}
			<img
				alt=""
				class="ct-fade-img"
				src={issue.image}
				width="342"
				height="513"
				loading="lazy"
				decoding="async"
				use:fadeIn
			/>
		{/if}
	</div>
	<div class="ct-ep-body">
		<div class="ct-ep-heading">
			{#if issue.url}
				<a {...detailLink(issue.url)} class="ct-ep-title">{heading}</a>
			{:else}
				<span class="ct-ep-title">{heading}</span>
			{/if}
		</div>
		<span class="ct-ep-sub ct-issue-sub">
			{dt.issueNumber(issue.number)}{issue.cover_date ? ` · ${issue.cover_date}` : ''}
		</span>
		{#if issue.read && !readonly}
			<button
				type="button"
				class="ct-ep-sub is-watched ct-issue-read ct-ep-sub-link"
				aria-label={`${dt.issueRead}. View your activity history`}
				onclick={showHistory}
			>
				<Check class="size-3.5" aria-hidden="true" />{dt.issueRead}
			</button>
		{:else if issue.read}
			<span class="ct-ep-sub is-watched ct-issue-read">
				<Check class="size-3.5" aria-hidden="true" />{dt.issueRead}
			</span>
		{/if}
	</div>
	{#if issue.read && !readonly}
		<button
			type="button"
			class="ct-ep-info ct-ep-history"
			title="View your activity history"
			aria-label={`View your activity history for ${heading}`}
			onclick={showHistory}
		>
			<History class="size-5" aria-hidden="true" />
		</button>
	{/if}
	{#if !readonly}
		<button
			type="button"
			class="ct-ep-info"
			title={dt.trackIssue(heading)}
			aria-label={dt.trackIssue(heading)}
			onclick={() => openTrack({ mediaType: issue.media_type, source: issue.source, mediaId: issue.media_id })}
		>
			<Plus class="size-5" aria-hidden="true" />
		</button>
	{/if}
</article>
