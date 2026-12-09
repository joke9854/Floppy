<script lang="ts">
	import { t } from '#lib/strings.ts';
	import Dialog from '#lib/ui/Dialog.svelte';
	import PickMenu from '#lib/ui/PickMenu.svelte';
	import { ht } from './strings.ts';
	import type { HistoryChoice } from './types.ts';

	/**
	 * The Filter History sheet (P4-E), as history.html's: a date range, media
	 * types, Activity or Release dates, a genre and (for all types or music)
	 * an implied genre. Apply changes the page's query; Clear removes them.
	 * The shared dialog (a bottom sheet on phones) with the Lists page's
	 * footer: Clear filters and Apply side by side.
	 */
	let {
		params,
		types,
		onapply,
		onclose
	}: {
		params: { get(name: string): string | null };
		types: HistoryChoice[];
		onapply: (changes: Record<string, string | null>) => void;
		onclose: () => void;
	} = $props();

	// svelte-ignore state_referenced_locally
	let start = $state(params.get('start-date') ?? '');
	// svelte-ignore state_referenced_locally
	let end = $state(params.get('end-date') ?? '');
	// svelte-ignore state_referenced_locally
	let picked = $state<string[]>((params.get('media_type') ?? '').split(',').filter(Boolean));
	// svelte-ignore state_referenced_locally
	// No pick is Activity, the page's default view; the menu lists it first.
	let release = $state(params.get('history_mode') === 'release' ? ['release'] : []);
	// svelte-ignore state_referenced_locally
	let genre = $state([params.get('genre') ?? ''].filter(Boolean));
	// svelte-ignore state_referenced_locally
	let implied = $state([params.get('implied_genre') ?? ''].filter(Boolean));
	let open = $state(true);
	const modes = [{ value: 'release', label: ht.releases }];
	const asChoices = (names: string[]) => names.map((name) => ({ value: name, label: name }));
	let genres = $state.raw<{ genres: string[]; implied_genres: string[] } | null>(null);

	const genreNames = $derived(asChoices(genres?.genres ?? genre));
	const impliedNames = $derived(asChoices(genres?.implied_genres ?? implied));
	const showImplied = $derived(picked.length === 0 || (picked.length === 1 && picked[0] === 'music'));

	$effect(() => {
		if (!open) onclose();
	});

	$effect(() => {
		fetch('/api/v1/history/genres/', { credentials: 'same-origin' })
			.then((response) => (response.ok ? response.json() : null))
			.then((body) => (genres = body ?? { genres: [], implied_genres: [] }))
			.catch(() => (genres = { genres: [], implied_genres: [] }));
	});

	function apply() {
		onapply({
			'start-date': start || null,
			'end-date': end || null,
			media_type: picked.join(',') || null,
			history_mode: release.length ? 'release' : null,
			genre: genre[0] || null,
			implied_genre: showImplied ? implied[0] || null : null
		});
	}
</script>

<Dialog bind:open title={ht.filterHistory} closeLabel={t.close} sheet>
	<div class="ct-history-form">
		<fieldset class="ct-history-field">
			<legend>{ht.dateRange}</legend>
			<div class="ct-history-sheet__grid">
				<label class="ct-history-date">
					<span>{ht.from}</span>
					<input type="date" bind:value={start} />
				</label>
				<label class="ct-history-date">
					<span>{ht.to}</span>
					<input type="date" bind:value={end} />
				</label>
			</div>
		</fieldset>
		<PickMenu label={ht.mediaType} options={types} bind:values={picked} placeholder={ht.allTypes} multiple />
		<PickMenu label={ht.viewMode} options={modes} bind:values={release} placeholder={ht.activity} />
		<PickMenu
			label={ht.genre}
			options={genreNames}
			bind:values={genre}
			placeholder={ht.allGenres}
			search={ht.filterGenres}
			disabled={!genres}
		/>
		{#if showImplied}
			<PickMenu
				label={ht.impliedGenre}
				options={impliedNames}
				bind:values={implied}
				placeholder={ht.allImpliedGenres}
				search={ht.filterImpliedGenres}
				disabled={!genres}
			/>
		{/if}
		<footer class="ct-history-sheet__actions">
			<button
				type="button"
				class="ct-history-btn"
				onclick={() =>
					onapply({
						'start-date': null,
						'end-date': null,
						media_type: null,
						history_mode: null,
						genre: null,
						implied_genre: null
					})}
			>
				{ht.clearFilters}
			</button>
			<button type="button" class="ct-history-btn is-primary" onclick={apply}>{ht.apply}</button>
		</footer>
	</div>
</Dialog>
