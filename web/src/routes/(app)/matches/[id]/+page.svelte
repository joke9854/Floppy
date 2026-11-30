<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/settings/settings.css';
	import '#lib/matchfix/matchfix.css';
	import { tick } from 'svelte';
	import { goto } from '$app/navigation';
	import { djangoWrite } from '#lib/csrf.ts';
	import {
		conflictValue,
		destinationPath,
		mappingText,
		parseMapping,
		playCount,
		type MatchConflict,
		type MatchPreview
	} from '#lib/matchfix/form.ts';
	import { mf } from '#lib/matchfix/strings.ts';
	import { detailHref } from '#lib/shell/nav.ts';
	import type { PageProps } from './$types';

	/**
	 * Fix match (P4-P2), as the Django page (integrations/match_fix.html):
	 * search TMDB for the right title of the same type, preview what moves,
	 * pick a side for each conflicting field and apply. Preview and apply are
	 * the match-fix API the apps use; the apply previews again first when the
	 * episode mapping was edited, since the preview's token covers it.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);
	const api = $derived(`/api/v1/integrations/match-fix/${data.screen.item.id}`);

	// svelte-ignore state_referenced_locally
	let query = $state(data.screen.query);
	let preview = $state<MatchPreview | null>(null);
	// The previewed TMDB title, for a second preview with an edited mapping.
	let destination = $state({ mediaId: '', title: '' });
	let mapping = $state('');
	let decisions = $state<Record<string, string>>({});
	let note = $state('');
	let busy = $state('');
	let failure = $state('');

	const conflicts = $derived(Object.entries((preview?.scalar_conflicts ?? {}) as Record<string, MatchConflict>));

	function search(event: SubmitEvent) {
		event.preventDefault();
		preview = null;
		const q = query.trim();
		goto(q ? `?q=${encodeURIComponent(q)}` : '?', { reset: false });
	}

	/** Post to the match-fix API; its errors are `{detail}`. */
	async function call(path: string, body: unknown, working: string) {
		busy = working;
		failure = '';
		try {
			const response = await djangoWrite(`${api}/${path}/`, 'POST', body);
			const answer = response.headers.get('content-type')?.includes('application/json') ? await response.json() : null;
			if (response.ok && answer) return answer;
			failure = answer?.detail || mf.failed;
		} catch {
			failure = mf.failed;
		} finally {
			busy = '';
		}
		return null;
	}

	async function showPreview(mediaId: string, title: string) {
		const answer = await call('preview', { destination_media_id: mediaId }, mf.previewing);
		if (!answer) return;
		preview = answer as MatchPreview;
		destination = { mediaId, title };
		mapping = mappingText(preview.episode_mapping);
		decisions = {};
		note = '';
		// The review sits under the search results; bring it into view.
		await tick();
		document.getElementById('ct-match-review')?.scrollIntoView({ block: 'start', behavior: 'smooth' });
	}

	async function apply(event: SubmitEvent) {
		event.preventDefault();
		if (!preview) return;
		const edited = parseMapping(mapping);
		if (!edited) {
			failure = mf.badMapping;
			return;
		}
		let current = preview;
		if (mappingText(edited) !== mappingText(current.episode_mapping)) {
			const again = await call(
				'preview',
				{ destination_media_id: destination.mediaId, episode_mapping: edited },
				mf.previewing
			);
			if (!again) return;
			current = preview = again as MatchPreview;
		}
		const moved = await call(
			'apply',
			{
				destination_item_id: current.destination_item_id,
				token: current.token,
				episode_mapping: edited,
				decisions,
				note
			},
			mf.applying
		);
		if (moved) await goto(detailHref(destinationPath(moved)));
	}

	function cancel() {
		preview = null;
		failure = '';
	}
</script>

<svelte:head><title>{mf.pageTitle}</title></svelte:head>

<main class="ct-match ct-settings-page px-5 pt-6 md:px-8 md:pt-8">
	<a class="ct-match__back" href={detailHref('/settings/integrations')}>← {mf.back}</a>
	<div>
		<h1 class="ct-page-title">{mf.title}</h1>
		<p class="ct-settings-note">{mf.intro(screen.item.media_type, screen.item.title)}</p>
	</div>

	<form class="ct-match__search ct-settings-search" role="search" onsubmit={search}>
		<input name="q" bind:value={query} placeholder={mf.searchLabel} aria-label={mf.searchLabel} />
		<button type="submit" class="ct-settings-button is-primary">{mf.search}</button>
	</form>

	{#if busy}<p class="ct-settings-note" role="status">{busy}</p>{/if}
	{#if screen.search_error}<p class="ct-settings-error" role="alert">{screen.search_error}</p>{/if}
	{#if failure}<p class="ct-settings-error" role="alert">{failure}</p>{/if}

	{#if screen.query && !screen.search_error}
		<ul class="ct-settings-rows">
			{#each screen.candidates as candidate (candidate.media_id)}
				<li class="ct-settings-row">
					<span>{candidate.title}{candidate.year ? ` (${candidate.year})` : ''}</span>
					<button
						type="button"
						class="ct-settings-button"
						disabled={!!busy}
						onclick={() => showPreview(candidate.media_id, candidate.title)}
					>
						{mf.preview}
					</button>
				</li>
			{:else}
				<li class="ct-settings-note">{mf.noResults}</li>
			{/each}
		</ul>
	{/if}

	{#if preview}
		<section class="ct-settings-section ct-match__review" aria-labelledby="ct-match-review">
			<h2 id="ct-match-review">{mf.review}</h2>
			<p class="ct-settings-note">{mf.reviewNote(destination.title)}</p>
			<ul class="ct-match__counts">
				<li>{mf.plays} {playCount(preview.counts)}</li>
				<li>{mf.collections} {preview.counts.collections ?? 0}</li>
				<li>{mf.lists} {preview.counts.lists ?? 0}</li>
				<li>{mf.references} {screen.reference_count}</li>
			</ul>
			<form class="ct-settings-page" onsubmit={apply}>
				{#if screen.item.media_type === 'tv'}
					<label class="ct-settings-field">
						{mf.mapping}
						<textarea rows="6" bind:value={mapping}></textarea>
					</label>
				{/if}
				{#each conflicts as [field, values] (field)}
					<label class="ct-settings-field ct-match__conflict">
						{field}: {conflictValue(values.source)} / {conflictValue(values.destination)}
						<select required bind:value={decisions[field]}>
							<option value="">{mf.choose}</option>
							<option value="source">{mf.useSource}</option>
							<option value="destination">{mf.useDestination}</option>
						</select>
					</label>
				{/each}
				<label class="ct-settings-field">
					{mf.note}
					<input maxlength="500" bind:value={note} />
				</label>
				<div class="ct-settings-actions">
					<button type="submit" class="ct-settings-button is-primary" disabled={!!busy}>{mf.apply}</button>
					<button type="button" class="ct-settings-button" onclick={cancel}>{mf.cancel}</button>
				</div>
			</form>
		</section>
	{/if}
</main>
