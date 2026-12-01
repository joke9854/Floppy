<script lang="ts">
	import Box from '@lucide/svelte/icons/box';
	import Check from '@lucide/svelte/icons/check';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import History from '@lucide/svelte/icons/history';
	import Link from '@lucide/svelte/icons/link';
	import PencilLine from '@lucide/svelte/icons/pencil-line';
	import Plus from '@lucide/svelte/icons/plus';
	import RefreshCw from '@lucide/svelte/icons/refresh-cw';
	import Tag from '@lucide/svelte/icons/tag';
	import { DropdownMenu } from 'bits-ui';
	import type { Snippet } from 'svelte';
	import { invalidateAll } from '$app/navigation';
	import { djangoForm } from '#lib/csrf.ts';
	import { detailHref } from '#lib/shell/nav.ts';
	import { notify, openActivity, openTrack, preloadTrack, type TrackTarget } from '#lib/track/open.svelte.ts';
	import type { DetailShell } from './api.ts';
	import { dt } from './strings.ts';

	type Tracking = NonNullable<DetailShell['tracking']>;

	/**
	 * The hero's tracking row, as the Django page's (detail_track_action.html,
	 * detail_action_buttons.html): the quick status menu (each status is one
	 * post; Edit details opens the track dialog), "+" (custom lists) and ⋯
	 * (links, tags, collection data, activity history, sync, Fix match).
	 */
	let {
		tracking,
		target,
		hasLinks,
		fixMatchUrl,
		onlinks,
		onchanged,
		middle
	}: {
		tracking: Tracking;
		target: TrackTarget;
		hasLinks: boolean;
		fixMatchUrl: string;
		onlinks: () => void;
		onchanged: () => void;
		/** Between the status menu and "+", as the page's row (the Trailer button). */
		middle?: Snippet;
	} = $props();

	let busy = $state(false);
	let listsUrl = $state<string | null>(null);
	let tagsUrl = $state<string | null>(null);
	const current = $derived(tracking.statuses.find((entry) => entry.value === tracking.status));

	async function setStatus(value: string) {
		if (busy || value === tracking.status) return;
		busy = true;
		try {
			const response = await djangoForm(
				tracking.status_url,
				{ ...tracking.status_fields, status: value, next: location.pathname },
				{ json: true }
			);
			const body = await response.json().catch(() => ({}));
			if (!response.ok || body.saved === false) throw new Error(body.error ?? '');
			notify(body.message ?? '');
			onchanged();
		} catch (error) {
			notify((error instanceof Error && error.message) || dt.actionFailed);
		} finally {
			busy = false;
		}
	}

	async function sync() {
		if (busy) return;
		busy = true;
		notify(dt.syncingMetadata);
		try {
			const response = await djangoForm(
				tracking.sync_url,
				{ ...tracking.sync_fields, next: location.pathname },
				{ json: true }
			);
			const body = await response.json().catch(() => ({}));
			if (!response.ok || body.saved === false) throw new Error(body.error ?? '');
			await invalidateAll();
			notify(body.message ?? '');
		} catch (error) {
			notify((error instanceof Error && error.message) || dt.actionFailed);
		} finally {
			busy = false;
		}
	}

	const item =
		'flex h-10 cursor-pointer items-center gap-3 rounded-ct-xs px-3 text-[14px] font-semibold text-text-secondary outline-none data-highlighted:bg-white/8 data-highlighted:text-text';
</script>

<DropdownMenu.Root>
	<DropdownMenu.Trigger
		class="ct-btn-quiet ct-status-trigger"
		aria-label={current ? dt.statusMenu(current.label) : dt.addToTracker}
		disabled={busy}
		onpointerenter={preloadTrack}
		onfocus={preloadTrack}
	>
		{#if current}
			<span class="ct-status-dot" data-status={current.value} aria-hidden="true"></span>
			<span>{current.label}</span>
		{:else}
			<Plus class="size-4" aria-hidden="true" />
			<span>{dt.addToTracker}</span>
		{/if}
		<ChevronDown class="size-4 opacity-70" aria-hidden="true" />
	</DropdownMenu.Trigger>
	<DropdownMenu.Portal>
		<DropdownMenu.Content
			side="bottom"
			align="start"
			sideOffset={8}
			class="ct-menu z-50 min-w-[220px] p-1.5 outline-none"
		>
			{#each tracking.statuses as status (status.value)}
				<DropdownMenu.Item class={item} onSelect={() => setStatus(status.value)}>
					<span class="flex-1">{status.label}</span>
					{#if status.value === tracking.status}<Check class="size-4 text-accent" aria-hidden="true" />{/if}
				</DropdownMenu.Item>
			{/each}
			<DropdownMenu.Separator class="my-1 h-px bg-white/8" />
			<DropdownMenu.Item class={item} onSelect={() => openTrack(target)}>{dt.editDetails}</DropdownMenu.Item>
		</DropdownMenu.Content>
	</DropdownMenu.Portal>
</DropdownMenu.Root>

{@render middle?.()}

{#if tracking.lists_url}
	<button
		type="button"
		class="ct-btn-quiet ct-btn-icon"
		aria-label={dt.addToLists}
		title={dt.addToLists}
		onclick={() => (listsUrl = tracking.lists_url)}
	>
		<Plus class="size-5" aria-hidden="true" />
	</button>
{/if}

<DropdownMenu.Root>
	<DropdownMenu.Trigger class="ct-btn-quiet ct-btn-icon" aria-label={dt.moreActions} title={dt.moreActions}>
		<Ellipsis class="size-5" aria-hidden="true" />
	</DropdownMenu.Trigger>
	<DropdownMenu.Portal>
		<DropdownMenu.Content
			side="bottom"
			align="end"
			sideOffset={8}
			class="ct-menu z-50 min-w-[260px] p-1.5 outline-none"
		>
			{#if hasLinks}
				<DropdownMenu.Item class={item} onSelect={onlinks}>
					<Link class="size-4 text-muted" aria-hidden="true" />{dt.sourceLinks}
				</DropdownMenu.Item>
			{/if}
			{#if tracking.tags_url}
				<DropdownMenu.Item class={item} onSelect={() => (tagsUrl = tracking.tags_url)}>
					<Tag class="size-4 text-muted" aria-hidden="true" />{dt.manageTags}
				</DropdownMenu.Item>
			{/if}
			{#if tracking.collection}
				<DropdownMenu.Item class={item} onSelect={() => openTrack({ ...target, tab: 'collection' })}>
					<Box class="size-4 text-muted" aria-hidden="true" />{dt.addCollection}
				</DropdownMenu.Item>
			{/if}
			<DropdownMenu.Item class={item} onSelect={() => openActivity(target)}>
				<History class="size-4 text-muted" aria-hidden="true" />{dt.activityHistory}
			</DropdownMenu.Item>
			{#if tracking.sync_url}
				<DropdownMenu.Item class={item} disabled={busy} onSelect={sync}>
					<RefreshCw class={['size-4 text-muted', busy && 'animate-spin']} aria-hidden="true" />{dt.syncMetadata}
				</DropdownMenu.Item>
			{/if}
			{#if fixMatchUrl}
				<DropdownMenu.Item>
					{#snippet child({ props })}
						<a {...props} href={detailHref(fixMatchUrl)} class={item}>
							<PencilLine class="size-4 text-muted" aria-hidden="true" />{dt.fixMatch}
						</a>
					{/snippet}
				</DropdownMenu.Item>
			{/if}
		</DropdownMenu.Content>
	</DropdownMenu.Portal>
</DropdownMenu.Root>

{#if listsUrl !== null}
	{#await import('#lib/discover/ListsDialog.svelte') then { default: ListsDialog }}
		<ListsDialog bind:url={listsUrl} />
	{/await}
{/if}
{#if tagsUrl !== null}
	{#await import('./TagsDialog.svelte') then { default: TagsDialog }}
		<TagsDialog bind:url={tagsUrl} />
	{/await}
{/if}
