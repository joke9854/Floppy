<script lang="ts">
	import Clock from '@lucide/svelte/icons/clock';
	import X from '@lucide/svelte/icons/x';
	import { BASE } from '#lib/paths.ts';
	import { notify } from '#lib/track/open.svelte.ts';
	import { clearSearches, deleteSearch, type PastSearch } from './history.ts';
	import { sr } from './strings.ts';
	import { searchQuery } from './types.ts';

	/** The Search page's history: open a past search, take one out, or clear them all. */
	let { history = $bindable() }: { history: PastSearch[] } = $props();

	let busy = $state(false);

	async function change(answer: () => Promise<PastSearch[]>) {
		if (busy) return;
		busy = true;
		try {
			history = await answer();
		} catch {
			notify(sr.historyFailed);
		} finally {
			busy = false;
		}
	}
</script>

<section class="ct-search-group" aria-labelledby="ct-recent-title">
	<div class="ct-recent-head">
		<h2 class="ct-search-group__title" id="ct-recent-title">{sr.recent}</h2>
		<button type="button" class="ct-recent-clear" disabled={busy} onclick={() => change(clearSearches)}>
			{sr.clearAll}
		</button>
	</div>
	<ul class="ct-search-list">
		{#each history as search (search.id)}
			<li class="ct-search-row ct-recent-row">
				<!-- Its results come from a provider: loaded on tap, never on hover. -->
				<a
					class="ct-search-row__link"
					href={`${BASE}/search${searchQuery({ q: search.query, media_type: search.media_type })}`}
					data-sveltekit-preload-data="tap"
				>
					<Clock class="size-4 shrink-0" aria-hidden="true" />
					<span class="ct-search-row__title">{search.query}</span>
					<span class="ct-search-row__meta">{search.media_type_label}</span>
				</a>
				<button
					type="button"
					class="ct-recent-remove"
					title={sr.removeSearch}
					aria-label={sr.removeSearchNamed(search.query)}
					disabled={busy}
					onclick={() => change(() => deleteSearch(search.id))}
				>
					<X class="size-4" aria-hidden="true" />
				</button>
			</li>
		{/each}
	</ul>
</section>
