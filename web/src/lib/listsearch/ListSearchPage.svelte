<script lang="ts">
	import '#lib/styles/screen.css';
	import './listsearch.css';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import Info from '@lucide/svelte/icons/info';
	import SearchIcon from '@lucide/svelte/icons/search';
	import { goto, invalidateAll } from '$app/navigation';
	import { page } from '$app/state';
	import { detailHref, reloadFor } from '#lib/shell/nav.ts';
	import Dialog from '#lib/ui/LazyDialog.svelte';
	import Preview from './Preview.svelte';
	import { ls } from './strings.ts';
	import { listSearchQuery, type ListSearchResult, type ListSearchScreen } from './types.ts';
	import { fadeIn } from '#lib/media/fade.ts';

	/**
	 * A list's Add New Item or Add Recommendation page (P4-M3b/c), as the
	 * Django pages (lists/add_item.html, recommend_item.html): the search
	 * with its type menu, searching as you type; the result cards; the
	 * preview dialog that adds or recommends. The URL holds the search.
	 */
	let { screen }: { screen: ListSearchScreen } = $props();

	const listHref = $derived(detailHref(screen.list.url));
	const typeLabel = $derived(screen.media_types.find((type) => type.value === screen.media_type)?.label ?? '');

	// svelte-ignore state_referenced_locally
	let text = $state(screen.query);
	let timer: ReturnType<typeof setTimeout> | undefined;
	let picked = $state.raw<ListSearchResult | null>(null);
	let previewOpen = $state(false);
	let notice = $state('');
	let noticeTimer: ReturnType<typeof setTimeout> | undefined;

	function search(q: string, mediaType: string) {
		clearTimeout(timer);
		const target = `${page.url.pathname}${listSearchQuery({ q: q.trim(), media_type: mediaType })}`;
		goto(target, { replace: true, reset: false });
	}

	function typed(next: string) {
		text = next;
		clearTimeout(timer);
		timer = setTimeout(() => search(next, screen.media_type), 300);
	}

	function open(result: ListSearchResult) {
		picked = result;
		previewOpen = true;
	}

	async function saved(message: string) {
		previewOpen = false;
		notice = message;
		clearTimeout(noticeTimer);
		noticeTimer = setTimeout(() => (notice = ''), 4000);
		await invalidateAll();
	}
</script>

<svelte:head><title>{ls.pageTitle(screen.mode, screen.list.name)}</title></svelte:head>

<main class="ct-listsearch mx-auto max-w-[1920px] px-4 pt-6 pb-28 md:px-8 md:pt-8">
	<div class="ct-listsearch__head">
		<a href={listHref} data-sveltekit-reload={reloadFor(listHref)} class="ct-listsearch__back">
			<ChevronLeft class="size-4" aria-hidden="true" />
			{ls.back(screen.list.name)}
		</a>
		<h1 class="ct-page-title">{ls.title(screen.mode)}</h1>
		<p class="ct-listsearch__sub">{ls.sub(screen.mode, screen.list.name)}</p>
	</div>

	<div class="ct-listsearch__card">
		<form
			class="ct-listsearch__bar"
			role="search"
			onsubmit={(event) => (event.preventDefault(), search(text, screen.media_type))}
		>
			<div class="ct-listsearch__field">
				<SearchIcon class="ct-listsearch__icon" aria-hidden="true" />
				<input
					type="search"
					autocomplete="off"
					aria-label={ls.placeholder(typeLabel)}
					placeholder={ls.placeholder(typeLabel)}
					value={text}
					oninput={(event) => typed(event.currentTarget.value)}
				/>
			</div>
			<div class="ct-listsearch__type">
				<select
					aria-label={ls.mediaType}
					value={screen.media_type}
					onchange={(event) => search(text, event.currentTarget.value)}
				>
					{#each screen.media_types as type (type.value)}
						<option value={type.value}>{type.label}</option>
					{/each}
				</select>
				<ChevronDown class="ct-listsearch__chevron" aria-hidden="true" />
			</div>
		</form>

		{#if screen.error}
			<div class="ct-listsearch__empty">
				<span class="ct-listsearch__badge"><Info class="size-8 text-amber-400" aria-hidden="true" /></span>
				<p class="ct-listsearch__error">{screen.error}</p>
				<p class="ct-listsearch__hint">{ls.later}</p>
			</div>
		{:else if screen.results.length}
			<ul class="ct-listsearch__grid">
				{#each screen.results as result (`${result.source}:${result.media_id}`)}
					<li>
						<button type="button" class="ct-listsearch-card" onclick={() => open(result)}>
							<span
								class="ct-listsearch-card__frame"
								class:is-square={result.media_type === 'music' || result.media_type === 'podcast'}
							>
								<img class="ct-fade-img" src={result.image} alt="" loading="lazy" decoding="async" use:fadeIn />
								{#if result.status_label}
									<span class="ct-listsearch-card__status" data-status={result.status}>{result.status_label}</span>
								{/if}
							</span>
							<span class="ct-listsearch-card__title">{result.title}</span>
							{#if result.year}<span class="ct-listsearch-card__year">{result.year}</span>{/if}
						</button>
					</li>
				{/each}
			</ul>
			{#if screen.total_pages > 1}
				<p class="ct-listsearch__pages">{ls.pageOf(screen.page, screen.total_pages)}</p>
			{/if}
		{:else if screen.query.length >= 2}
			<div class="ct-listsearch__empty">
				<span class="ct-listsearch__badge"><SearchIcon class="size-8" aria-hidden="true" /></span>
				<p>{ls.noResults(screen.query)}</p>
				<p class="ct-listsearch__hint">{ls.tryAgain}</p>
			</div>
		{:else}
			<div class="ct-listsearch__empty">
				<span class="ct-listsearch__badge"><SearchIcon class="size-8" aria-hidden="true" /></span>
				<p>{ls.start}</p>
			</div>
		{/if}
	</div>
</main>

<Dialog
	bind:open={previewOpen}
	closeLabel={ls.close}
	title={ls.details(
		picked ? (screen.media_types.find((t) => t.value === picked?.media_type)?.label ?? typeLabel) : typeLabel
	)}
>
	{#if picked}
		<Preview
			listId={screen.list.id}
			mode={screen.mode}
			result={picked}
			onclose={() => (previewOpen = false)}
			onsaved={saved}
		/>
	{/if}
</Dialog>

{#if notice}
	<p class="ct-listsearch-notice" role="status">{notice}</p>
{/if}
