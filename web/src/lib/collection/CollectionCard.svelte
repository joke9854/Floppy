<script lang="ts">
	import HistoryIcon from '@lucide/svelte/icons/history';
	import ListPlus from '@lucide/svelte/icons/list-plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import { detailLink } from '#lib/details/link.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import { openTrack } from '#lib/track/open.svelte.ts';
	import { co } from './strings.ts';
	import type { CollectionEntry } from './types.ts';

	/**
	 * A Collection card, as the page's (media_card.html with no tracked
	 * media): the poster with the partial-collection badge, the title and
	 * year (an episode's number instead), and the card's actions over the poster (Add to tracker, Add to
	 * custom lists, the history): on hover or focus with a
	 * mouse, always on touch screens.
	 */
	let { entry, onlists }: { entry: CollectionEntry; onlists: (url: string) => void } = $props();

	const square = $derived(entry.media_type === 'music' || entry.media_type === 'podcast');
	// The page's card: Mark watched on an episode, Add to tracker otherwise.
	const trackLabel = $derived(entry.media_type === 'episode' ? co.markWatched : co.track);
	const partial = $derived(entry.completeness?.is_partial ? entry.completeness : null);

	function track() {
		const target = entry.track;
		if (!target) return;
		openTrack({
			mediaType: target.media_type,
			source: target.source,
			mediaId: target.media_id,
			season: target.season_number,
			episode: target.episode_number,
			instanceId: null
		});
	}
</script>

<article class={['ct-poster-card ct-collection-card', square && 'is-square']} data-media-type={entry.media_type}>
	<a {...detailLink(entry.url)} class="ct-poster-link">
		<span class="ct-poster-frame">
			<img
				alt={entry.title}
				class="ct-poster-img ct-fade-img"
				src={entry.poster}
				srcset={entry.poster_srcset || undefined}
				sizes={entry.poster_srcset ? '176px' : undefined}
				width="342"
				height={square ? 342 : 513}
				loading="lazy"
				decoding="async"
				use:fadeIn
			/>
			{#if partial}
				<span class="ct-collection-card__badge" title={co.partialTitle(partial.collected, partial.total)}>
					{co.partialBadge(partial.collected, partial.total)}
				</span>
			{/if}
		</span>
		<span class="ct-poster-title">{entry.title}</span>
		<span class="ct-poster-sub">{entry.subtitle}</span>
	</a>
	<div class="ct-collection-card__actions">
		{#if entry.track}
			<button
				type="button"
				class="ct-collection-card__action"
				title={trackLabel}
				aria-label="{trackLabel}: {entry.title}"
				onclick={track}
			>
				<Pencil class="size-4" aria-hidden="true" />
			</button>
		{/if}
		{#if entry.lists_url}
			<button
				type="button"
				class="ct-collection-card__action"
				title={co.lists}
				aria-label="{co.lists}: {entry.title}"
				onclick={() => onlists(entry.lists_url)}
			>
				<ListPlus class="size-4" aria-hidden="true" />
			</button>
		{/if}
		{#if entry.history_url}
			<a
				{...detailLink(entry.history_url)}
				class="ct-collection-card__action"
				title={co.history}
				aria-label="{co.history}: {entry.title}"
			>
				<HistoryIcon class="size-4" aria-hidden="true" />
			</a>
		{/if}
	</div>
</article>
