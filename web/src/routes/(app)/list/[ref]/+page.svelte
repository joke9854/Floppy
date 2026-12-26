<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/library/library.css';
	import '#lib/lists/lists.css';
	import Check from '@lucide/svelte/icons/check';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import Funnel from '@lucide/svelte/icons/funnel';
	import LayoutGrid from '@lucide/svelte/icons/layout-grid';
	import ListChecks from '@lucide/svelte/icons/list-checks';
	import ListPlus from '@lucide/svelte/icons/list-plus';
	import Pencil from '@lucide/svelte/icons/pencil';
	import TableIcon from '@lucide/svelte/icons/table-2';
	import { untrack } from 'svelte';
	import { goto, invalidate, replaceState } from '$app/navigation';
	import { page as appPage } from '$app/state';
	import { djangoForm } from '#lib/csrf.ts';
	import ColumnMenu from '#lib/library/LazyColumnMenu.svelte';
	import type { LibraryCard as Card } from '#lib/library/query.ts';
	import { ld } from '#lib/lists/strings.ts';
	import { listPageQuery, sortDirection, toggleValue, type ListsScreen } from '#lib/lists/types.ts';
	import { BASE } from '#lib/paths.ts';
	import { detailHref, reloadFor } from '#lib/shell/nav.ts';
	import type { ListPage } from './+page.server.ts';
	import type { PageProps } from './$types';

	/**
	 * A list's page, as the Django page (lists/list_detail.html, P4-I2) for its
	 * editors: the header with completion, the Public chip and Links,
	 * collaborators, the type breakdown; Add New Item and the list menu; search,
	 * type, status, sort, grid or table with its columns, custom order with
	 * the move buttons, select mode with the Library's bulk bar, and more items
	 * on scroll. A smart list (smart_list_detail.html, P4-I3) shows its rules
	 * summary, and Edit Smart Rules opens the builder, which saves as it goes.
	 * Recommendations and Activity History open as dialogs; Add New Item, Add
	 * Recommendation and Export are the Django pages. Another user's public list
	 * opens view-only (P4-O4b): its owner, Recommend Item and Export, no editing.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.page);
	const list = $derived(screen.list!);
	const reference = $derived(appPage.params.ref ?? '');
	const here = $derived(`${BASE}/list/${encodeURIComponent(reference)}`);

	// Pages fetched again before a refresh (a move, a bulk action), handed to
	// the new data in the same update so the grid keeps its length and scroll.
	let carry: { cards: Card[]; next: number; last: number } | null = null;
	const carried = $derived.by(() => {
		void screen;
		const pages = carry;
		carry = null;
		return pages;
	});
	// Cards loaded past the first page; a new page of data (a filter, a sort)
	// replaces them in the same update, so keyed rows never repeat.
	let extra = $derived.by((): Card[] => {
		const first = new Set((screen.cards ?? []).map((card) => card.key));
		return (carried?.cards ?? []).filter((card) => !first.has(card.key));
	});
	let nextPage = $derived(carried ? carried.next : screen.has_next ? (screen.page ?? 1) + 1 : 0);
	let lastPage = $derived(carried?.last ?? screen.page ?? 1);
	const loadedCards = $derived([...(screen.cards ?? []), ...extra]);
	// The order after a move, on screen before the server answers. The page's
	// next data (or a failed save) replaces it.
	let arranged = $state.raw<{ for: ListPage; cards: Card[] } | null>(null);
	const cards = $derived(arranged?.for === screen ? arranged.cards : loadedCards);
	let loadingMore = $state(false);
	let sentinel = $state<HTMLDivElement>();
	let search = $derived(screen.q ?? '');
	let searchTimer: ReturnType<typeof setTimeout> | undefined;
	let editingOrder = $state(false);
	let lastMove: Promise<unknown> = Promise.resolve();
	let movesWaiting = 0;
	let notice = $state('');
	let actionsMenu = $state<HTMLDetailsElement>();
	let sortMenu = $state<HTMLDetailsElement>();
	let selecting = $state(false);
	let selected = $state<number[]>([]);
	let formOpen = $state(false);
	let formLoaded = $state(false);
	let editingRules = $state(false);
	let recommendationsOpen = $state(false);
	let recommendationsLoaded = $state(false);
	let activityOpen = $state(false);
	let activityLoaded = $state(false);
	const listForm = () => import('#lib/lists/ListForm.svelte');

	function go(changes: Parameters<typeof listPageQuery>[1]) {
		goto(`${here}${listPageQuery(appPage.url.searchParams, changes)}`, { reset: false });
	}

	function onSearch(value: string) {
		clearTimeout(searchTimer);
		searchTimer = setTimeout(() => go({ q: value || null }), 300);
	}

	async function fetchPage(query: string, number: number): Promise<ListPage | null> {
		const response = await fetch(
			`/api/v1/lists/page/${encodeURIComponent(reference)}/${query}${query ? '&' : '?'}page=${number}`,
			{ credentials: 'same-origin', headers: { accept: 'application/json' } }
		);
		return response.ok ? ((await response.json()) as ListPage) : null;
	}

	async function loadMore() {
		if (loadingMore || !nextPage) return;
		loadingMore = true;
		const query = listPageQuery(appPage.url.searchParams);
		try {
			const next = await fetchPage(query, nextPage);
			if (!next || listPageQuery(appPage.url.searchParams) !== query) return;
			const shown = new Set(cards.map((card) => card.key));
			extra = [...extra, ...(next.cards ?? []).filter((card) => !shown.has(card.key))];
			nextPage = next.has_next ? (next.page ?? nextPage) + 1 : 0;
			lastPage = next.page ?? nextPage;
		} finally {
			loadingMore = false;
		}
	}

	/** Reload the page's data with every page loaded so far. */
	async function refresh() {
		const query = listPageQuery(appPage.url.searchParams);
		const pages: Card[] = [];
		let next = 0;
		for (let number = 2; number <= lastPage; number += 1) {
			const loaded = await fetchPage(query, number);
			if (!loaded) break;
			pages.push(...(loaded.cards ?? []));
			next = loaded.has_next ? number + 1 : 0;
		}
		carry = lastPage > 1 && pages.length ? { cards: pages, next, last: lastPage } : null;
		await invalidate('floppy:list');
	}

	// Here, not in the shared list strings, which the Album page also loads.
	const SMART_NO_ADD = 'Smart lists update from their rules. Edit the rules to change items.';

	// Add New Item on a smart list comes back here (?notice=smart) to say why,
	// as Django's message after its redirect; the address loses the flag.
	$effect(() => {
		if (appPage.url.searchParams.get('notice') !== 'smart') return;
		untrack(() => {
			notice = SMART_NO_ADD;
			const clean = new URL(appPage.url.href);
			clean.searchParams.delete('notice');
			replaceState(clean, appPage.state);
		});
	});

	$effect(() => {
		if (!sentinel || !nextPage) return;
		const observer = new IntersectionObserver(
			(entries) => {
				if (entries.some((entry) => entry.isIntersecting)) loadMore();
			},
			{ rootMargin: '1200px 0px' }
		);
		observer.observe(sentinel);
		return () => observer.disconnect();
	});

	/** The cards with one moved; null when its new place is not on screen. */
	function rearranged(key: number, action: 'first' | 'back' | 'next' | 'last'): Card[] | null {
		// In a filtered list, the next place in the whole list may be a hidden item's.
		if (filtering && (action === 'back' || action === 'next')) return null;
		const from = cards.findIndex((card) => card.key === key);
		if (from < 0 || (nextPage && (action === 'last' || from === cards.length - 1))) return null;
		const to = { first: 0, back: Math.max(0, from - 1), next: from + 1, last: cards.length }[action];
		const rest = cards.filter((card) => card.key !== key);
		return [...rest.slice(0, to), cards[from], ...rest.slice(to)];
	}

	async function move(key: number, action: 'first' | 'back' | 'next' | 'last') {
		const next = rearranged(key, action);
		if (next) arranged = { for: screen, cards: next };
		movesWaiting += 1;
		// Saved one after another, in the order they were pressed. The whole
		// list is renumbered, so items beyond the loaded page keep their order.
		const saved = lastMove.then(async () => {
			const response = await djangoForm(screen.urls!.reorder, { item_id: String(key), action }).catch(() => null);
			if (!response?.ok) notice = ld.failed;
		});
		lastMove = saved;
		await saved;
		movesWaiting -= 1;
		if (movesWaiting) return;
		// The server's own order, once the last move is in.
		await refresh();
		if (!movesWaiting) arranged = null;
	}

	function openDialog(which: 'activity' | 'recommendations') {
		if (actionsMenu) actionsMenu.open = false;
		if (which === 'activity') {
			activityLoaded = true;
			activityOpen = true;
		} else {
			recommendationsLoaded = true;
			recommendationsOpen = true;
		}
	}

	function toggleSelected(key: number) {
		selected = selected.includes(key) ? selected.filter((id) => id !== key) : [...selected, key];
	}

	async function bulkDone(message: string) {
		selecting = false;
		selected = [];
		notice = message;
		await refresh();
	}

	// The edit dialog takes the index's shape: its urls come from this page.
	const formScreen = $derived({
		urls: {
			create: '',
			edit: screen.urls!.edit,
			delete: screen.urls!.delete,
			edit_form: screen.urls!.edit_form.replace(`/${list.id}/`, '/{id}/'),
			profile: '',
			url_template: screen.urls!.url_template
		},
		tag_options: []
	} as unknown as ListsScreen);

	async function saved(location: string | null) {
		if (location) window.location.assign(location);
		else {
			// A deleted list is gone: back to the index.
			const response = await fetch(`/api/v1/lists/page/${encodeURIComponent(reference)}/`, {
				credentials: 'same-origin'
			});
			const next = response.ok ? await response.json() : null;
			if (!next?.handled) goto(`${BASE}/lists`);
			else await invalidate('floppy:list');
		}
	}

	const sortLabel = $derived(screen.sorts?.find((sort) => sort.value === screen.sort)?.label ?? '');
	const statuses = $derived(screen.current_statuses ?? []);
	const types = $derived(screen.current_media_types ?? []);
	/** A filter button's words: all, the one picked, or the first and how many more (the Django page's "Movie +1"). */
	function picked(values: string[], options: { value: string; label: string }[] | undefined, none: string): string {
		if (!values.length) return none;
		const first = options?.find((option) => option.value === values[0])?.label ?? values[0];
		return values.length > 1 ? `${first} +${values.length - 1}` : first;
	}
	const typeLabel = $derived(picked(types, screen.media_types, ld.allTypes2));
	const statusLabel = $derived(picked(statuses, screen.statuses, ld.status));
	const filtering = $derived(Boolean(screen.q) || types.length > 0 || statuses.length > 0);
</script>

<svelte:head><title>{list.name} - Floppy</title></svelte:head>

<main class="ct-lists mx-auto max-w-[1920px] px-4 pt-6 md:px-8 md:pt-8">
	<header class="ct-lists-head">
		<div class="ct-list-page__title">
			<h1 class="ct-page-title">{list.name}</h1>
			<p class="ct-page-sub">
				{ld.items(list.items_count)}
				{#if list.completion_percent !== null && list.completion_percent !== undefined}
					· <button
						type="button"
						class="ct-tip"
						data-tip={ld.completedOf(list.completed_count, list.items_count)}
						aria-label="{ld.complete(list.completion_percent)}, {ld.completedOf(
							list.completed_count,
							list.items_count
						)}"
					>
						{ld.complete(list.completion_percent)}
					</button>
				{/if}
				{#if list.owner}· <a class="ct-list-page__owner" href={detailHref(list.owner_url)}>
						{list.owner}
					</a>{/if}
			</p>
			<div class="ct-list-page__chips">
				{#if screen.smart}<span class="ct-chip is-static">{ld.smartList}</span>{/if}
				{#if list.is_public}
					<details class="ct-lists-menu">
						<summary class="ct-chip is-static">
							{ld.public} · {ld.links}
							<ChevronDown class="size-3" aria-hidden="true" />
						</summary>
						<div class="ct-lists-menu__panel is-left">
							{#each list.links as link (link.label)}<a href={link.href} data-sveltekit-reload>{link.label}</a>{/each}
						</div>
					</details>
				{/if}
				{#if list.collaborators_count > 1}<span class="ct-chip is-static">
						{ld.collaborators(list.collaborators_count)}
					</span>{/if}
				{#if (screen.breakdown ?? []).length > 1}
					<details class="ct-lists-menu">
						<summary class="ct-chip is-static">{ld.breakdown}</summary>
						<div class="ct-lists-menu__panel is-left ct-list-breakdown">
							{#each screen.breakdown ?? [] as slice (slice.value)}
								<span><i style:background={slice.color}></i>{slice.label}<b>{slice.count} · {slice.percent}%</b></span>
							{/each}
						</div>
					</details>
				{/if}
			</div>
		</div>
		<div class="ct-list-page__actions">
			{#if screen.bulk}
				<button
					type="button"
					class="ct-lists-button"
					aria-pressed={selecting}
					onclick={() => {
						selecting = !selecting;
						selected = [];
					}}
				>
					<ListChecks class="size-4" aria-hidden="true" />{selecting ? ld.cancelSelect : ld.select}
				</button>
			{/if}
			<div class="ct-lists-split">
				{#if !list.can_edit}
					<!-- Another user's list (P4-O4b): what Django offers a viewer. -->
					{#if list.can_recommend}
						<a
							class="ct-lists-button is-primary"
							href={detailHref(screen.urls!.recommend)}
							data-sveltekit-reload={reloadFor(detailHref(screen.urls!.recommend))}
						>
							{ld.recommendItem}
						</a>
					{:else}
						<a class="ct-lists-button is-primary" href={screen.urls!.export} data-sveltekit-reload>{ld.exportCsv}</a>
					{/if}
				{:else if screen.smart}
					<button
						type="button"
						class="ct-lists-button is-primary"
						aria-pressed={editingRules}
						onclick={() => (editingRules = !editingRules)}
					>
						{#if editingRules}<Check class="size-4" aria-hidden="true" />{:else}<Pencil
								class="size-4"
								aria-hidden="true"
							/>{/if}{editingRules ? ld.doneEditing : ld.editRules}
					</button>
				{:else}
					<a
						class="ct-lists-button is-primary"
						href={detailHref(screen.urls!.add_item)}
						data-sveltekit-reload={reloadFor(detailHref(screen.urls!.add_item))}
					>
						<ListPlus class="size-4" aria-hidden="true" />{ld.addItem}
					</a>
				{/if}
				{#if list.can_edit || list.can_recommend}
					<details class="ct-lists-menu" bind:this={actionsMenu}>
						<summary class="ct-lists-button is-primary is-icon" aria-label={ld.moreActions} title={ld.moreActions}>
							<ChevronDown class="size-4" aria-hidden="true" />
						</summary>
						<div class="ct-lists-menu__panel">
							{#if list.can_edit && !screen.smart}<a
									href={detailHref(screen.urls!.add_item)}
									data-sveltekit-reload={reloadFor(detailHref(screen.urls!.add_item))}
								>
									{ld.addItem}
								</a>{/if}
							{#if list.can_recommend}<a
									href={detailHref(screen.urls!.recommend)}
									data-sveltekit-reload={reloadFor(detailHref(screen.urls!.recommend))}
								>
									{ld.addRecommendation}
								</a>{/if}
							{#if list.can_edit}
								<button
									type="button"
									onclick={() => {
										if (actionsMenu) actionsMenu.open = false;
										formLoaded = true;
										formOpen = true;
									}}
								>
									{ld.editList}
								</button>
								<button type="button" onclick={() => openDialog('activity')}>{ld.activity}</button>
								{#if list.can_recommend && list.recommendation_count > 0}
									<button type="button" onclick={() => openDialog('recommendations')}>{ld.recommendations}</button>
								{/if}
							{/if}
							<a href={screen.urls!.export} data-sveltekit-reload>{ld.exportCsv}</a>
						</div>
					</details>
				{/if}
			</div>
		</div>
	</header>

	{#if list.description}<p class="ct-list-page__description">{list.description}</p>{/if}

	{#if screen.smart && editingRules}
		{#await import('#lib/lists/SmartRules.svelte') then { default: SmartRules }}
			<SmartRules smart={screen.smart} sort={screen.sort ?? ''} direction={screen.direction ?? ''} onsaved={refresh} />
		{/await}
	{:else if screen.smart}
		<div class="ct-smart-summary">
			<h2>{ld.smartRules}</h2>
			{#each screen.smart.summary as chip (chip.label)}<span><b>{chip.label}</b>{chip.value}</span>{/each}
		</div>
	{/if}

	<div class="ct-lists-toolbar">
		{#if screen.smart && list.can_edit && !editingRules}
			<!-- A smart list's search and filters are its rules, as on the Django page. -->
			{#await import('#lib/lists/SmartRules.svelte') then { default: SmartRules }}
				<SmartRules
					smart={screen.smart}
					sort={screen.sort ?? ''}
					direction={screen.direction ?? ''}
					onsaved={refresh}
					compact
				/>
			{/await}
		{:else if !screen.smart || !list.can_edit}
			<!-- A visitor filters a smart list like any other, as on the Django page. -->
			<label class="ct-lists-search">
				<input
					type="search"
					placeholder={ld.search}
					aria-label={ld.search}
					bind:value={search}
					oninput={(event) => onSearch(event.currentTarget.value)}
				/>
			</label>
			<details class="ct-lists-menu">
				<summary class="ct-lists-button" aria-label="{ld.type}: {typeLabel}">
					<Funnel class="size-4" aria-hidden="true" />{typeLabel}
				</summary>
				<div class="ct-lists-menu__panel is-left">
					<button type="button" aria-current={types.length === 0 ? 'true' : undefined} onclick={() => go({ type: [] })}>
						{ld.allTypes}
					</button>
					{#each screen.media_types ?? [] as option (option.value)}
						<button
							type="button"
							aria-current={types.includes(option.value) ? 'true' : undefined}
							onclick={() => go({ type: toggleValue(types, option.value) })}
						>
							{option.label}
						</button>
					{/each}
				</div>
			</details>
			<details class="ct-lists-menu">
				<summary class="ct-lists-button" aria-label="{ld.status}: {statusLabel}">
					<Funnel class="size-4" aria-hidden="true" />{statusLabel}
				</summary>
				<div class="ct-lists-menu__panel is-left">
					{#each screen.statuses ?? [] as option (option.value)}
						<button
							type="button"
							aria-current={(option.value === 'All' ? statuses.length === 0 : statuses.includes(option.value))
								? 'true'
								: undefined}
							onclick={() => go({ status: toggleValue(statuses, option.value, 'All') })}
						>
							{option.label}
						</button>
					{/each}
				</div>
			</details>
		{/if}
		<details class="ct-lists-menu" bind:this={sortMenu}>
			<summary class="ct-lists-button">
				{sortLabel} <span aria-hidden="true">{screen.direction === 'asc' ? '↑' : '↓'}</span>
			</summary>
			<div class="ct-lists-menu__panel">
				{#each screen.sorts ?? [] as option (option.value)}
					<button
						type="button"
						aria-current={screen.sort === option.value ? 'true' : undefined}
						onclick={() => {
							if (sortMenu) sortMenu.open = false;
							go({
								sort: option.value,
								direction: sortDirection(option.value, screen.sort ?? '', screen.direction ?? 'desc')
							});
						}}
					>
						{option.label}
					</button>
				{/each}
				{#if screen.ordering}
					<!-- In the sort menu, as the Django page's Custom sort options. -->
					<hr />
					<button
						type="button"
						onclick={() => {
							if (sortMenu) sortMenu.open = false;
							editingOrder = !editingOrder;
						}}
					>
						{editingOrder ? ld.doneOrder : ld.editOrder}
					</button>
				{/if}
			</div>
		</details>
		{#if editingOrder}
			<button type="button" class="ct-lists-button is-primary" onclick={() => (editingOrder = false)}>
				<Check class="size-4" aria-hidden="true" />{ld.doneOrder}
			</button>
		{/if}
		<div class="ct-list-page__view">
			{#if screen.layout === 'table' && screen.urls?.columns}
				<ColumnMenu
					mediaType={screen.column_media_type ?? 'all'}
					sort={screen.sort ?? ''}
					config={screen.column_config ?? []}
					defaults={screen.default_column_config ?? []}
					tableType="list"
				/>
			{/if}
			<div class="ct-view-switch" role="group" aria-label={ld.layout}>
				<button
					type="button"
					title={ld.grid}
					aria-label={ld.grid}
					aria-pressed={screen.layout !== 'table'}
					onclick={() => go({ layout: 'grid' })}
				>
					<LayoutGrid class="size-4" aria-hidden="true" />
				</button>
				<button
					type="button"
					title={ld.table}
					aria-label={ld.table}
					aria-pressed={screen.layout === 'table'}
					onclick={() => go({ layout: 'table' })}
				>
					<TableIcon class="size-4" aria-hidden="true" />
				</button>
			</div>
		</div>
	</div>

	{#if filtering}<p class="ct-list-page__summary">{ld.results(list.filtered_count)}</p>{/if}

	{#if cards.length}
		{#if screen.layout === 'table'}
			{#await import('#lib/library/LibraryTable.svelte') then { default: LibraryTable }}
				<LibraryTable
					columns={screen.columns ?? []}
					{cards}
					{selecting}
					{selected}
					ontoggle={toggleSelected}
					ongenre={() => {}}
				/>
			{/await}
		{:else}
			<!-- The card loads with the grid, which keeps the page within its budget. -->
			{#await import('#lib/library/LibraryCard.svelte') then { default: LibraryCard }}
				<div class="ct-library-grid" data-phone-grid={data.mobileGrid}>
					{#each cards as card (card.key)}
						<div class="ct-list-page__cell">
							<LibraryCard
								{card}
								lists={screen.card_lists ?? []}
								menu={!!data.username}
								{selecting}
								selected={selected.includes(card.key)}
								ontoggle={toggleSelected}
								onnotice={(message) => (notice = message)}
							/>
							{#if editingOrder}
								<div class="ct-list-page__move" role="group">
									<button
										type="button"
										title={ld.moveFirst}
										aria-label={ld.moveFirst}
										onclick={() => move(card.key, 'first')}
									>
										⇤
									</button>
									<button
										type="button"
										title={ld.moveBack}
										aria-label={ld.moveBack}
										onclick={() => move(card.key, 'back')}
									>
										←
									</button>
									<button
										type="button"
										title={ld.moveNext}
										aria-label={ld.moveNext}
										onclick={() => move(card.key, 'next')}
									>
										→
									</button>
									<button
										type="button"
										title={ld.moveLast}
										aria-label={ld.moveLast}
										onclick={() => move(card.key, 'last')}
									>
										⇥
									</button>
								</div>
							{/if}
						</div>
					{/each}
				</div>
			{/await}
		{/if}
		{#if nextPage}
			<div bind:this={sentinel} class="ct-lists-more" aria-live="polite">
				{#if loadingMore}{ld.loadingMore}{/if}
			</div>
		{/if}
		{#if selecting && screen.bulk}
			{#await import('#lib/library/BulkBar.svelte') then { default: BulkBar }}
				<BulkBar bulk={screen.bulk} {selected} onclear={() => (selected = [])} ondone={bulkDone} />
			{/await}
		{/if}
	{:else if filtering}
		<section class="ct-lists-empty">
			<h2>{ld.noResults}</h2>
			{#if screen.q}<p>{ld.noResultsQuery(screen.q)}</p>{/if}
		</section>
	{:else}
		<section class="ct-lists-empty">
			<h2>{ld.empty}</h2>
			{#if list.can_edit && !screen.smart}<a
					class="ct-lists-button is-primary"
					href={detailHref(screen.urls!.add_item)}
					data-sveltekit-reload={reloadFor(detailHref(screen.urls!.add_item))}
				>
					{ld.addItem}
				</a>{/if}
		</section>
	{/if}
</main>

{#if notice}<p class="ct-list-page__notice" role="status">{notice}</p>{/if}

{#if recommendationsLoaded}
	{#await import('#lib/lists/ListRecommendations.svelte') then { default: ListRecommendations }}
		<ListRecommendations
			bind:open={recommendationsOpen}
			url={screen.urls!.recommendations}
			ondone={(message) => {
				notice = message;
				void refresh();
			}}
		/>
	{/await}
{/if}

{#if activityLoaded}
	{#await import('#lib/lists/ListActivity.svelte') then { default: ListActivity }}
		<ListActivity bind:open={activityOpen} url={screen.urls!.activity} />
	{/await}
{/if}

{#if formLoaded}
	{#await listForm() then { default: ListForm }}
		<ListForm bind:open={formOpen} listId={list.id} screen={formScreen} onsaved={saved} />
	{/await}
{/if}
