<script lang="ts">
	import SearchIcon from '@lucide/svelte/icons/search';
	import type { ParentMatch } from './form.ts';
	import { cr } from './strings.ts';

	/**
	 * The page's parent TV show or season search (search/parent_tv and
	 * parent_season): matches load as you type (from two characters); a
	 * pick fills the field and sets the id the form posts. Editing the text
	 * again clears the pick, so a stale parent is never posted.
	 */
	let {
		kind,
		id,
		label,
		placeholder,
		value = $bindable('')
	}: { kind: 'tv' | 'season'; id: string; label: string; placeholder: string; value?: string } = $props();

	let text = $state('');
	let results = $state.raw<ParentMatch[] | null>(null);
	let query = $state('');
	let failed = $state(false);
	let timer: ReturnType<typeof setTimeout> | undefined;
	let ticket = 0;

	async function load(q: string) {
		const mine = ++ticket;
		if (q.length <= 1) {
			results = null;
			query = '';
			return;
		}
		try {
			const params = new URLSearchParams({ kind, q });
			const response = await fetch(`/api/v1/create/parents/?${params}`, {
				credentials: 'same-origin',
				headers: { accept: 'application/json' }
			});
			if (!response.ok) throw new Error(String(response.status));
			const body = (await response.json()) as { results: ParentMatch[] };
			if (mine !== ticket) return;
			results = body.results;
			query = q;
			failed = false;
		} catch {
			if (mine !== ticket) return;
			results = null;
			failed = true;
		}
	}

	function typed(next: string) {
		text = next;
		value = '';
		clearTimeout(timer);
		timer = setTimeout(() => load(next.trim()), 300);
	}

	function pick(match: ParentMatch) {
		value = String(match.id);
		text = match.selected;
		results = null;
		query = '';
	}
</script>

<div class="ct-create-field">
	<label for={id}>{label}</label>
	<div class="ct-create-parent">
		<SearchIcon class="ct-create-parent__icon" aria-hidden="true" />
		<input
			{id}
			type="text"
			autocomplete="off"
			{placeholder}
			value={text}
			aria-controls="{id}-results"
			oninput={(event) => typed(event.currentTarget.value)}
		/>
		<div id="{id}-results" class="ct-create-parent__results" aria-live="polite">
			{#if results?.length}
				<ul class="ct-create-parent__list">
					{#each results as match (match.id)}
						<li><button type="button" onclick={() => pick(match)}>{match.label}</button></li>
					{/each}
				</ul>
			{:else if results && query}
				<p class="ct-create-parent__empty">{kind === 'tv' ? cr.noShows(query) : cr.noSeasons(query)}</p>
			{:else if failed}
				<p class="ct-create-parent__empty">{cr.searchFailed}</p>
			{/if}
		</div>
	</div>
</div>
