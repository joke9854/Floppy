<script lang="ts">
	import HistoryIcon from '@lucide/svelte/icons/history';
	import ListPlus from '@lucide/svelte/icons/list-plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import { DropdownMenu } from 'bits-ui';
	import { detailLink } from '#lib/details/link.ts';
	import { t } from '#lib/strings.ts';
	import type { components } from '#lib/api/client.ts';
	import { addToList } from './actions.ts';
	import { lt } from './menu-strings.ts';
	import { editTracking } from './track.ts';

	type Choice = { value: string; label: string };
	type Track = components['schemas']['LibraryTrackTarget'];

	/**
	 * A Library card's hover buttons (media_card.html's overlay): over a
	 * darkened poster, Edit tracking, Add to custom lists and the activity
	 * history, on hover or keyboard focus. Mouse only: touch screens keep the
	 * card's "⋯" menu. Loaded on the first hover (bundle budget).
	 */
	let {
		title,
		track,
		url,
		historyUrl,
		lists,
		itemId,
		onnotice
	}: {
		title: string;
		track: Track | null;
		url: string;
		historyUrl: string;
		lists: Choice[];
		itemId: number;
		onnotice?: (message: string) => void;
	} = $props();

	let listsOpen = $state(false);

	async function onaddtolist(list: Choice) {
		try {
			onnotice?.((await addToList([itemId], list.value)).message);
		} catch {
			onnotice?.(t.bulkFailed);
		}
	}

	const item =
		'flex h-10 cursor-pointer items-center gap-3 rounded-ct-xs px-3 text-[14px] font-semibold text-text-secondary outline-none data-highlighted:bg-white/8 data-highlighted:text-text';
</script>

<div class={['ct-card-actions', listsOpen && 'is-open']}>
	<button
		type="button"
		class="ct-card-action"
		title={lt.editTracking}
		aria-label="{lt.editTracking}: {title}"
		onclick={() => editTracking(track, url)}
	>
		<Pencil class="size-4" aria-hidden="true" />
	</button>
	{#if lists.length}
		<DropdownMenu.Root bind:open={listsOpen}>
			<DropdownMenu.Trigger
				class="ct-card-action"
				title={lt.addToCustomLists}
				aria-label="{lt.addToCustomLists}: {title}"
			>
				<ListPlus class="size-4" aria-hidden="true" />
			</DropdownMenu.Trigger>
			<DropdownMenu.Portal>
				<DropdownMenu.Content
					side="bottom"
					align="center"
					sideOffset={6}
					class="ct-menu z-50 max-h-[min(60dvh,400px)] min-w-[200px] overflow-y-auto p-1.5 outline-none"
				>
					{#each lists as list (list.value)}
						<DropdownMenu.Item class={item} onSelect={() => onaddtolist(list)}>{list.label}</DropdownMenu.Item>
					{/each}
				</DropdownMenu.Content>
			</DropdownMenu.Portal>
		</DropdownMenu.Root>
	{/if}
	{#if historyUrl}
		<a {...detailLink(historyUrl)} class="ct-card-action" title={lt.viewHistory} aria-label="{lt.viewHistory}: {title}">
			<HistoryIcon class="size-4" aria-hidden="true" />
		</a>
	{/if}
</div>
