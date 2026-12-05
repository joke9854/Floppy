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
	import Trash from '@lucide/svelte/icons/trash-2';
	import { DropdownMenu } from 'bits-ui';
	import type { Snippet } from 'svelte';
	import { invalidateAll } from '$app/navigation';
	import { djangoForm, djangoWrite } from '#lib/csrf.ts';
	import { detailHref } from '#lib/shell/nav.ts';
	import {
		notify,
		openActivity,
		openCollection,
		openTrack,
		preloadTrack,
		type TrackTarget
	} from '#lib/track/open.svelte.ts';
	import type { DetailShell } from './api.ts';
	import { detailLink } from './link.ts';
	import { dt } from './strings.ts';

	type Tracking = NonNullable<DetailShell['tracking']>;

	/**
	 * The hero's tracking row, as the Django page's (detail_track_action.html,
	 * detail_action_buttons.html): the quick status menu (each status is one
	 * post; Edit details opens the track dialog), "+" (custom lists) and ⋯
	 * (links, tags, collection data, activity history, sync, Fix match, and
	 * an artist's or album's Delete all plays).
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
		/** Absent: no Edit details (a podcast show with no uuid). */
		target?: TrackTarget;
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
	// The status on screen: the picked one until the page's data catches up.
	let picked = $state<{ from: string | null; value: string } | null>(null);
	const status = $derived(picked && picked.from === tracking.status ? picked.value : tracking.status);
	const current = $derived(tracking.statuses.find((entry) => entry.value === status));

	async function setStatus(value: string) {
		if (busy || value === status) return;
		busy = true;
		picked = { from: tracking.status, value };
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
			picked = null;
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
			// Music syncs through the API, titles and shows through the page's form.
			const response = tracking.sync_url.startsWith('/api/')
				? await djangoWrite(tracking.sync_url, 'POST')
				: await djangoForm(tracking.sync_url, { ...tracking.sync_fields, next: location.pathname }, { json: true });
			const body = await response.json().catch(() => ({}));
			if (!response.ok || body.saved === false) throw new Error(body.error ?? '');
			await invalidateAll();
			notify(body.message || dt.synced);
		} catch (error) {
			notify((error instanceof Error && error.message) || dt.actionFailed);
		} finally {
			busy = false;
		}
	}

	async function deletePlays() {
		const plays = tracking.delete_plays;
		if (!plays || busy || !confirm(plays.confirm)) return;
		busy = true;
		try {
			const response = await djangoForm(plays.url, {}, { json: true });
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
			{#each tracking.statuses as choice (choice.value)}
				<DropdownMenu.Item class={item} onSelect={() => setStatus(choice.value)}>
					<span class="flex-1">{choice.label}</span>
					{#if choice.value === status}<Check class="size-4 text-accent" aria-hidden="true" />{/if}
				</DropdownMenu.Item>
			{/each}
			{#if target}
				<DropdownMenu.Separator class="my-1 h-px bg-white/8" />
				<DropdownMenu.Item class={item} onSelect={() => openTrack(target)}>{dt.editDetails}</DropdownMenu.Item>
			{/if}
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
			{#if tracking.collection && target}
				<DropdownMenu.Item class={item} onSelect={() => openCollection(target)}>
					<Box class="size-4 text-muted" aria-hidden="true" />{dt.addCollection}
				</DropdownMenu.Item>
			{/if}
			{#if tracking.history_url}
				<DropdownMenu.Item>
					{#snippet child({ props })}
						<a {...props} {...detailLink(tracking.history_url)} class={item}>
							<History class="size-4 text-muted" aria-hidden="true" />{dt.activityHistory}
						</a>
					{/snippet}
				</DropdownMenu.Item>
			{:else if target}
				<DropdownMenu.Item class={item} onSelect={() => openActivity(target)}>
					<History class="size-4 text-muted" aria-hidden="true" />{dt.activityHistory}
				</DropdownMenu.Item>
			{/if}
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
			{#if tracking.delete_plays}
				<DropdownMenu.Separator class="my-1 h-px bg-white/8" />
				<DropdownMenu.Item class={[item, 'text-error!']} disabled={busy} onSelect={deletePlays}>
					<Trash class="size-4" aria-hidden="true" />{tracking.delete_plays.label}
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
