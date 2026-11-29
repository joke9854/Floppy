<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/tags/tags.css';
	import TagIcon from '@lucide/svelte/icons/tag';
	import Trash from '@lucide/svelte/icons/trash-2';
	import { goto, invalidateAll } from '$app/navigation';
	import { djangoForm } from '#lib/csrf.ts';
	import { genreLink } from '#lib/details/link.ts';
	import { tg } from '#lib/tags/strings.ts';
	import type { TagsScreenTag } from '#lib/tags/types.ts';
	import Button from '#lib/ui/Button.svelte';
	import Dialog from '#lib/ui/LazyDialog.svelte';
	import type { PageProps } from './$types';

	/**
	 * Tags (P4-O1), as the Django page (app/tag_index.html): the user's tags
	 * sorted by name or by use, each with its item count and a chip per
	 * Library type opening that type's list filtered by the tag, and the
	 * delete button, which asks first and posts to the Django view.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);

	let picked = $state.raw<TagsScreenTag | null>(null);
	let confirmOpen = $state(false);
	let busy = $state(false);
	let failure = $state('');
	let notice = $state('');
	let noticeTimer: ReturnType<typeof setTimeout> | undefined;

	function sortBy(sort: 'name' | 'count') {
		if (sort !== screen.sort) goto(sort === 'name' ? '?' : `?sort=${sort}`, { replace: true, reset: false });
	}

	function ask(tag: TagsScreenTag) {
		picked = tag;
		failure = '';
		confirmOpen = true;
	}

	async function remove() {
		if (!picked || busy) return;
		busy = true;
		failure = '';
		try {
			const response = await djangoForm('/tag_delete', { tag_id: String(picked.id) });
			// A 404 is a tag already gone (another tab): the reload drops it.
			if (!response.ok && response.status !== 404) throw new Error(String(response.status));
			confirmOpen = false;
			notice = tg.deleted(picked.name);
			clearTimeout(noticeTimer);
			noticeTimer = setTimeout(() => (notice = ''), 4000);
			await invalidateAll();
		} catch {
			failure = tg.failed;
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>{tg.pageTitle}</title></svelte:head>

<main class="mx-auto max-w-[1000px] px-5 pt-6 pb-28 md:px-8 md:pt-8">
	<div class="ct-page-head ct-tags__head">
		<div>
			<h1 class="ct-page-title">{tg.title}</h1>
			<p class="ct-page-sub">{tg.sub}</p>
		</div>
		<div class="ct-tags__sort" role="group" aria-label={tg.sortBy}>
			<button type="button" class="ct-status-tab" aria-pressed={screen.sort === 'name'} onclick={() => sortBy('name')}>
				{tg.byName}
			</button>
			<button
				type="button"
				class="ct-status-tab"
				aria-pressed={screen.sort === 'count'}
				onclick={() => sortBy('count')}
			>
				{tg.byCount}
			</button>
		</div>
	</div>

	{#if screen.tags.length}
		<ul class="ct-tags__list">
			{#each screen.tags as tag (tag.id)}
				<li class="ct-tag-row">
					<div class="ct-tag-row__main">
						<div class="ct-tag-row__name">
							<TagIcon class="size-4 flex-none text-muted" aria-hidden="true" />
							<strong>{tag.name}</strong>
							<span class="ct-tag-row__count">{tg.items(tag.item_count)}</span>
						</div>
						{#if tag.types.length}
							<div class="ct-tag-row__chips">
								{#each tag.types as type (type.media_type)}
									<a {...genreLink(type.url)}>{type.label} ({type.count})</a>
								{/each}
							</div>
						{/if}
					</div>
					<button
						type="button"
						class="ct-tag-row__delete"
						title={tg.deleteTitle}
						aria-label={tg.deleteLabel(tag.name)}
						onclick={() => ask(tag)}
					>
						<Trash class="size-4" aria-hidden="true" />
					</button>
				</li>
			{/each}
		</ul>
	{:else}
		<p class="ct-tags__empty">{tg.empty}</p>
	{/if}
</main>

<Dialog bind:open={confirmOpen} title={tg.deleteTitle}>
	{#if picked}
		<div class="ct-tags-confirm">
			<p>{tg.confirm(picked.name)}</p>
			{#if failure}<p class="ct-tags-confirm__error" role="alert">{failure}</p>{/if}
			<div class="ct-tags-confirm__actions">
				<Button size="sm" variant="ghost" onclick={() => (confirmOpen = false)}>{tg.cancel}</Button>
				<Button size="sm" class="ct-tags-confirm__delete" disabled={busy} onclick={remove}>
					{busy ? tg.deleting : tg.delete}
				</Button>
			</div>
		</div>
	{/if}
</Dialog>

{#if notice}
	<p class="ct-tags-notice" role="status">{notice}</p>
{/if}
