<script lang="ts">
	import '#lib/styles/cards.css';
	import '#lib/styles/screen.css';
	import '#lib/collection/collection.css';
	import ArrowDown from '@lucide/svelte/icons/arrow-down';
	import ArrowUp from '@lucide/svelte/icons/arrow-up';
	import Box from '@lucide/svelte/icons/box';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import LayoutGrid from '@lucide/svelte/icons/layout-grid';
	import SearchIcon from '@lucide/svelte/icons/search';
	import Table from '@lucide/svelte/icons/table';
	import { goto } from '$app/navigation';
	import { page as appPage } from '$app/state';
	import CollectionCard from '#lib/collection/CollectionCard.svelte';
	import { clearFilters, collectionQuery, pickSort, type CollectionChanges } from '#lib/collection/query.ts';
	import { co } from '#lib/collection/strings.ts';
	import type { CollectionEntry, CollectionScreen } from '#lib/collection/types.ts';
	import { detailLink } from '#lib/details/link.ts';
	import ListsDialog from '#lib/discover/ListsDialog.svelte';
	import ChoiceMenu from '#lib/library/ChoiceMenu.svelte';
	import { BASE } from '#lib/paths.ts';
	import type { PageProps } from './$types';

	/**
	 * Collection (P4-O2), as the Django page (app/collection_list.html): the
	 * search, the type, format, resolution, HDR, rating and completeness
	 * filters, the sort and its direction, the grid or table, 20 entries at a
	 * time as it scrolls, the partial-collection badges and the empty states.
	 * The URL holds the state; the page edits nothing itself, as the Django
	 * page (a card opens the Track and Lists dialogs, as the page's card).
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);
	const filters = $derived(screen.filters);
	const choices = $derived(screen.choices);
	const here = `${BASE}/collection`;

	// Entries past the first page; a new first page (a filter, a sort)
	// replaces them in the same update, so keyed rows never repeat.
	let extra = $derived.by((): CollectionEntry[] => {
		void screen;
		return [];
	});
	let nextPage = $derived(screen.has_next ? screen.page + 1 : 0);
	const entries = $derived([...screen.entries, ...extra]);
	let loadingMore = $state(false);
	let sentinel = $state<HTMLDivElement>();
	// svelte-ignore state_referenced_locally
	let search = $state(screen.q);
	let searchTimer: ReturnType<typeof setTimeout> | undefined;
	let listsUrl = $state<string | null>(null);

	const typeOptions = $derived([
		{ value: 'all', label: co.allTypes },
		...choices.media_types.map((type) => ({ value: type.value, label: type.label }))
	]);
	const valueOptions = (any: string, values: string[]) => [
		{ value: 'all', label: any },
		...values.map((value) => ({ value, label: value }))
	];
	const ratingOptions = [
		{ value: 'all', label: co.anyRating },
		{ value: 'rated', label: co.rated },
		{ value: 'not_rated', label: co.notRated }
	];
	const completenessOptions = [
		{ value: 'all', label: co.any },
		{ value: 'partial', label: co.partial },
		{ value: 'full', label: co.full }
	];
	const sortLabel = $derived(choices.sorts.find((sort) => sort.value === screen.sort)?.label ?? screen.sort);

	type Menu = { key: keyof typeof filters; label: string; options: { value: string; label: string }[] };
	const menus = $derived(
		[
			{ key: 'type', label: co.type, options: typeOptions },
			choices.formats.length && {
				key: 'format',
				label: co.format,
				options: valueOptions(co.anyFormat, choices.formats)
			},
			choices.resolutions.length && {
				key: 'resolution',
				label: co.resolution,
				options: valueOptions(co.anyResolution, choices.resolutions)
			},
			choices.hdr.length && { key: 'hdr', label: co.hdr, options: valueOptions(co.anyHdr, choices.hdr) },
			{ key: 'rating', label: co.rating, options: ratingOptions },
			choices.completeness && { key: 'completeness', label: co.completeness, options: completenessOptions }
		].filter(Boolean) as Menu[]
	);
	const activeFilters = $derived(Object.values(filters).filter((value) => value !== 'all').length);

	function go(changes: CollectionChanges) {
		goto(`${here}${collectionQuery(appPage.url.searchParams, changes)}`, { replace: true, reset: false });
	}

	function onSearch(value: string) {
		search = value;
		clearTimeout(searchTimer);
		searchTimer = setTimeout(() => go({ q: value.trim() || null }), 300);
	}

	function sortBy(value: string) {
		go(pickSort(screen.sort, screen.direction, value));
	}

	function optionLabel(menu: Menu): string {
		const value = filters[menu.key];
		return menu.options.find((option) => option.value === value)?.label ?? value;
	}

	async function loadMore() {
		if (loadingMore || !nextPage) return;
		loadingMore = true;
		const query = collectionQuery(appPage.url.searchParams);
		try {
			const response = await fetch(`/api/v1/collection/screen/${query}${query ? '&' : '?'}page=${nextPage}`, {
				credentials: 'same-origin',
				headers: { accept: 'application/json' }
			});
			if (!response.ok) return;
			const next = (await response.json()) as CollectionScreen;
			// A filter changed while this page loaded: drop it.
			if (collectionQuery(appPage.url.searchParams) !== query) return;
			const shown = new Set(entries.map((entry) => entry.key));
			extra = [...extra, ...next.entries.filter((entry) => !shown.has(entry.key))];
			nextPage = next.has_next ? next.page + 1 : 0;
		} finally {
			loadingMore = false;
		}
	}

	$effect(() => {
		if (!sentinel || !nextPage) return;
		const observer = new IntersectionObserver(
			(items) => {
				if (items.some((item) => item.isIntersecting)) loadMore();
			},
			{ rootMargin: '400px 0px' }
		);
		observer.observe(sentinel);
		return () => observer.disconnect();
	});
</script>

<svelte:head><title>{co.pageTitle}</title></svelte:head>

<main class="mx-auto max-w-[1536px] px-5 pt-6 pb-28 md:px-8 md:pt-8">
	<div class="ct-page-head ct-collection-page__head">
		<h1 class="ct-page-title">{co.title}</h1>
	</div>

	<div class="ct-collection-page__bar">
		<label class="ct-collection-page__search">
			<span class="sr-only">{co.search}</span>
			<SearchIcon aria-hidden="true" />
			<input
				type="search"
				autocomplete="off"
				placeholder={co.searchPlaceholder}
				value={search}
				oninput={(event) => onSearch(event.currentTarget.value)}
			/>
		</label>

		<div class="ct-collection-page__menus">
			{#each menus as menu (menu.key)}
				<ChoiceMenu
					label={menu.label}
					options={menu.options}
					value={filters[menu.key]}
					triggerClass={['ct-collection-button', filters[menu.key] !== 'all' && 'is-active'].filter(Boolean).join(' ')}
					onselect={(value) => go({ [menu.key]: value })}
				>
					{#snippet trigger()}
						<small>{menu.label}</small>
						{optionLabel(menu)}
						<ChevronDown class="size-4" aria-hidden="true" />
					{/snippet}
				</ChoiceMenu>
			{/each}
			{#if activeFilters}
				<button type="button" class="ct-collection-page__clear" onclick={() => go(clearFilters())}>{co.clear}</button>
			{/if}

			<ChoiceMenu
				label={co.sort}
				options={choices.sorts}
				value={screen.sort}
				triggerClass="ct-collection-button"
				onselect={sortBy}
			>
				{#snippet trigger()}
					<small>{co.sort}</small>
					{sortLabel}
					<ChevronDown class="size-4" aria-hidden="true" />
				{/snippet}
			</ChoiceMenu>
			<button
				type="button"
				class="ct-collection-button"
				title={screen.direction === 'asc' ? co.ascending : co.descending}
				aria-label={screen.direction === 'asc' ? co.ascending : co.descending}
				onclick={() => sortBy(screen.sort)}
			>
				{#if screen.direction === 'asc'}<ArrowUp class="size-4" aria-hidden="true" />{:else}<ArrowDown
						class="size-4"
						aria-hidden="true"
					/>{/if}
			</button>
		</div>

		<div class="ct-collection-page__layout" role="group" aria-label={co.layout}>
			<button
				type="button"
				title={co.grid}
				aria-label={co.grid}
				aria-pressed={screen.layout === 'grid'}
				onclick={() => go({ layout: null })}
			>
				<LayoutGrid class="size-5" aria-hidden="true" />
			</button>
			<button
				type="button"
				title={co.table}
				aria-label={co.table}
				aria-pressed={screen.layout === 'table'}
				onclick={() => go({ layout: 'table' })}
			>
				<Table class="size-5" aria-hidden="true" />
			</button>
		</div>
	</div>

	{#if !entries.length}
		<div class="ct-collection-page__empty">
			<span class="ct-collection-page__empty-badge"><Box class="size-8" aria-hidden="true" /></span>
			<h2>{screen.filtered ? co.noMatches : co.empty}</h2>
			<p>{screen.filtered ? co.noMatchesHint : co.emptyHint}</p>
		</div>
	{:else if screen.layout === 'table'}
		<div class="ct-collection-page__table-wrap">
			<table class="ct-collection-page__table">
				<thead>
					<tr>
						<th>{co.colTitle}</th>
						<th>{co.colType}</th>
						<th>{co.colFormat}</th>
						<th>{co.colResolution}</th>
						<th>{co.colCollected}</th>
					</tr>
				</thead>
				<tbody>
					{#each entries as entry (entry.key)}
						<tr>
							<td>
								<a {...detailLink(entry.url)} class="ct-collection-page__title">
									<img src={entry.poster} alt="" loading="lazy" decoding="async" />
									<span>{entry.title}</span>
									{#if entry.completeness?.is_partial}
										<span
											class="ct-collection-page__row-badge"
											title={co.partialTitle(entry.completeness.collected, entry.completeness.total)}
										>
											{co.partialRow(entry.completeness.collected, entry.completeness.total)}
										</span>
									{/if}
								</a>
							</td>
							<td>{entry.type_label}</td>
							<td>{entry.format || co.none}</td>
							<td>{entry.resolution || co.none}</td>
							<td>{entry.collected}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{:else}
		<div class="ct-collection-page__grid">
			{#each entries as entry (entry.key)}
				<CollectionCard {entry} onlists={(url) => (listsUrl = url)} />
			{/each}
		</div>
	{/if}

	{#if nextPage}
		<div bind:this={sentinel} class="ct-collection-page__more" aria-live="polite">
			{#if loadingMore}{co.loadingMore}{/if}
		</div>
	{/if}
</main>

<ListsDialog bind:url={listsUrl} />
