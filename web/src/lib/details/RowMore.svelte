<script lang="ts">
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import type { RowActions } from './RowMenu.svelte';
	import { dt } from './strings.ts';

	/** A row's ⋯ button, for rows with more than their plays. The menu itself is the page's one RowMenu. */
	let {
		title,
		row,
		open = false,
		onopen
	}: { title: string; row: RowActions; open?: boolean; onopen: (anchor: HTMLElement) => void } = $props();
</script>

{#if row.lists_url || row.history || row.score_url}
	<button
		type="button"
		class="ct-media-more"
		aria-label={dt.moreFor(title)}
		aria-haspopup="menu"
		aria-expanded={open}
		onpointerenter={() => import('./RowMenu.svelte')}
		onfocus={() => import('./RowMenu.svelte')}
		onclick={(event) => onopen(event.currentTarget)}
	>
		<Ellipsis class="size-5" aria-hidden="true" />
	</button>
{/if}
