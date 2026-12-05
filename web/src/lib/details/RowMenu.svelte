<script lang="ts">
	import './rating.css';
	import Headphones from '@lucide/svelte/icons/headphones';
	import History from '@lucide/svelte/icons/history';
	import Plus from '@lucide/svelte/icons/plus';
	import Star from '@lucide/svelte/icons/star';
	import { DropdownMenu } from 'bits-ui';
	import { djangoForm } from '#lib/csrf.ts';
	import { notify, openActivity } from '#lib/track/open.svelte.ts';
	import type { components } from '#lib/api/client.ts';
	import { dt } from './strings.ts';

	/**
	 * A song's or episode's ⋯ menu (detail_music_track_actions.html,
	 * podcast_episode_list.html): its plays, your lists, its activity history
	 * and, for a song you have played, its rating. One menu serves every row,
	 * anchored to the button that opened it.
	 */
	export type RowActions = {
		lists_url: string;
		history: components['schemas']['MediaActivityTarget'] | null;
		score?: number | null;
		score_url?: string | null;
	};
	let {
		anchor = $bindable(),
		row,
		max = 10,
		onplays,
		onrated
	}: {
		/** The button that opened it; null while closed. */
		anchor: HTMLElement | null;
		row: RowActions | null;
		max?: number;
		onplays: () => void;
		/** At once, with the new score; again with the old one when saving it failed. */
		onrated?: (score: number | null) => void;
	} = $props();

	let listsUrl = $state<string | null>(null);

	let hover = $state<number | null>(null);

	async function rate(value: number) {
		if (!row?.score_url) return;
		const before = row.score ?? null;
		onrated?.(before === value ? null : value);
		try {
			const response = await djangoForm(row.score_url, { score: String(value), toggle: 'true' });
			if (!response.ok) throw new Error(String(response.status));
		} catch {
			onrated?.(before);
			notify(dt.actionFailed);
		}
	}

	function history() {
		if (!row?.history) return;
		openActivity({ mediaType: row.history.media_type, source: row.history.source, mediaId: row.history.media_id });
	}

	const item =
		'flex h-10 cursor-pointer items-center gap-3 rounded-ct-xs px-3 text-[14px] font-semibold text-text-secondary outline-none data-highlighted:bg-white/8 data-highlighted:text-text';
</script>

{#if anchor && row}
	<DropdownMenu.Root open onOpenChange={(open) => !open && (anchor = null)}>
		<DropdownMenu.Portal>
			<DropdownMenu.Content
				customAnchor={anchor}
				side="bottom"
				align="end"
				sideOffset={6}
				class="ct-menu z-50 min-w-[240px] p-1.5 outline-none"
				onCloseAutoFocus={(event) => {
					event.preventDefault();
				}}
			>
				<DropdownMenu.Item class={item} onSelect={onplays}>
					<Headphones class="size-4 text-muted" aria-hidden="true" />{dt.playsTitle}
				</DropdownMenu.Item>
				{#if row.lists_url}
					<DropdownMenu.Item class={item} onSelect={() => (listsUrl = row.lists_url)}>
						<Plus class="size-4 text-muted" aria-hidden="true" />{dt.addToLists}
					</DropdownMenu.Item>
				{/if}
				{#if row.history}
					<DropdownMenu.Item class={item} onSelect={history}>
						<History class="size-4 text-muted" aria-hidden="true" />{dt.activityHistory}
					</DropdownMenu.Item>
				{/if}
				{#if row.score_url}
					<DropdownMenu.Separator class="my-1 h-px bg-white/8" />
					<DropdownMenu.Group aria-label={dt.yourScore}>
						<div class="ct-rating-menu is-inline" role="presentation" onpointerleave={() => (hover = null)}>
							{#each Array.from({ length: max }, (_, index) => index + 1) as value (value)}
								<DropdownMenu.Item
									class={['ct-rating-menu__item', value <= (hover ?? row.score ?? 0) && 'is-on']}
									aria-label={dt.ratingOf(value, max)}
									onpointerenter={() => (hover = value)}
									onSelect={() => rate(value)}
								>
									<Star class="size-4" aria-hidden="true" />
									<span>{value}</span>
								</DropdownMenu.Item>
							{/each}
						</div>
					</DropdownMenu.Group>
				{/if}
			</DropdownMenu.Content>
		</DropdownMenu.Portal>
	</DropdownMenu.Root>
{/if}

{#if listsUrl !== null}
	{#await import('#lib/discover/ListsDialog.svelte') then { default: ListsDialog }}
		<ListsDialog bind:url={listsUrl} />
	{/await}
{/if}
