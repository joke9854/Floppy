<script lang="ts">
	import History from '@lucide/svelte/icons/history';
	import ListPlus from '@lucide/svelte/icons/list-plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Star from '@lucide/svelte/icons/star';
	import { BASE } from '#lib/paths.ts';
	import { detailHref, reloadFor } from '#lib/shell/nav.ts';
	import { openTrack } from '#lib/track/open.svelte.ts';
	import { ht } from './strings.ts';
	import type { HistoryEntry } from './types.ts';
	import { fadeIn } from '#lib/media/fade.ts';

	/**
	 * One play (P4-E), as ct/history_row.html: its local time, poster, title,
	 * the episode or play line, runtime and score; Edit tracking (the web track
	 * dialog for that play), Add to custom lists (the Lists dialog Discover and
	 * the detail pages open) and this title's history. The Library card's icons.
	 */
	let { entry, onlists }: { entry: HistoryEntry; onlists: (url: string) => void } = $props();

	const href = $derived(entry.href ? detailHref(entry.href) : '');
</script>

<li class="ct-history-row" data-media-type={entry.media_type}>
	<span class="ct-history-time" title={entry.time_title}>{entry.time}</span>
	<a class="ct-history-main" href={href || undefined} data-sveltekit-reload={reloadFor(href) || undefined}>
		<img
			alt=""
			class={['ct-fade-img', 'ct-history-poster', entry.square && 'is-square']}
			src={entry.poster}
			width="48"
			height={entry.square ? 48 : 72}
			loading="lazy"
			decoding="async"
			use:fadeIn
		/>
		<span class="ct-history-text">
			<span class="ct-history-title">{entry.title}</span>
			<span class="ct-history-sub">
				{#if entry.code}<span class="ct-history-code">{entry.code}</span>{/if}
				{#if entry.subtitle}<span>{entry.subtitle}</span>{/if}
			</span>
			{#if entry.runtime || entry.score}
				<span class="ct-history-meta">
					{#if entry.runtime}<span>{entry.runtime}</span>{/if}
					{#if entry.score}
						<span class="ct-history-score"><Star class="size-3" aria-hidden="true" />{entry.score}</span>
					{/if}
				</span>
			{/if}
		</span>
	</a>
	{#if entry.history_query !== null}
		<div class="ct-history-actions">
			{#if entry.track}
				{@const target = entry.track}
				<button
					type="button"
					class="ct-history-action"
					title={ht.editTracking}
					aria-label={ht.editTracking}
					onclick={() =>
						openTrack({
							mediaType: target.media_type,
							source: target.source,
							mediaId: target.media_id,
							season: target.season_number,
							episode: target.episode_number,
							instanceId: target.instance_id
						})}
				>
					<Pencil class="size-4" aria-hidden="true" />
				</button>
			{/if}
			{#if entry.lists_url}
				<button
					type="button"
					class="ct-history-action"
					title={ht.addToLists}
					aria-label={ht.addToLists}
					onclick={() => onlists(entry.lists_url)}
				>
					<ListPlus class="size-4" aria-hidden="true" />
				</button>
			{/if}
			<a
				class="ct-history-action is-history"
				href="{BASE}/history?{entry.history_query}"
				title={ht.viewHistory}
				aria-label={ht.viewHistory}
			>
				<History class="size-4" aria-hidden="true" />
			</a>
		</div>
	{/if}
</li>
