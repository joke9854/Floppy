<script lang="ts">
	import ListPlus from '@lucide/svelte/icons/list-plus';
	import Plus from '@lucide/svelte/icons/plus';
	import Star from '@lucide/svelte/icons/star';
	import { djangoForm } from '#lib/csrf.ts';
	import { ls } from './strings.ts';
	import {
		previewUrl,
		submitFields,
		submitPath,
		type ListPreview,
		type ListSearchMode,
		type ListSearchResult
	} from './types.ts';
	import { fadeIn } from '#lib/media/fade.ts';

	/**
	 * The preview dialog's body (lists/components/add_item_preview_modal.html
	 * and recommend_preview_modal.html): the poster, date, score, genres,
	 * synopsis and details; then Add to List or Recommend (with a note), or
	 * why it can't be added.
	 */
	let {
		listId,
		mode,
		result,
		onclose,
		onsaved
	}: {
		listId: number;
		mode: ListSearchMode;
		result: ListSearchResult;
		onclose: () => void;
		onsaved: (message: string) => void;
	} = $props();

	let preview = $state.raw<ListPreview | null>(null);
	let loadFailed = $state(false);
	let note = $state('');
	let busy = $state(false);
	let failure = $state('');
	let expanded = $state(false);

	$effect(() => {
		const url = previewUrl(listId, mode, result);
		let live = true;
		preview = null;
		loadFailed = false;
		fetch(url, { credentials: 'same-origin', headers: { accept: 'application/json' } })
			.then((response) => {
				if (!response.ok) throw new Error(String(response.status));
				return response.json() as Promise<ListPreview>;
			})
			.then(
				(body) => live && (preview = body),
				() => live && (loadFailed = true)
			);
		return () => (live = false);
	});

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		if (!preview) return;
		busy = true;
		failure = '';
		try {
			const response = await djangoForm(submitPath(listId, mode), submitFields(mode, preview, note.trim()), {
				json: true
			});
			const body = (await response.json().catch(() => null)) as {
				saved: boolean;
				message?: string;
				error?: string;
			} | null;
			if (!response.ok || !body?.saved) {
				failure = body?.error || ls.failed;
				return;
			}
			onsaved(body.message ?? '');
		} catch {
			failure = ls.failed;
		} finally {
			busy = false;
		}
	}
</script>

{#if loadFailed}
	<p class="ct-listsearch-preview__note">{ls.previewFailed}</p>
	<button type="button" class="ct-listsearch-button" onclick={onclose}>{ls.close}</button>
{:else if !preview}
	<p class="ct-listsearch-preview__note">{ls.loading}</p>
{:else}
	<div class="ct-listsearch-preview">
		<div class="ct-listsearch-preview__head">
			<img src={preview.image} alt={preview.title} class="ct-listsearch-preview__poster ct-fade-img" use:fadeIn />
			<div class="min-w-0 flex-1">
				<h3 class="ct-listsearch-preview__title">{preview.title}</h3>
				<p class="ct-listsearch-preview__meta">{preview.media_type_label}</p>
				{#if preview.date}<p class="ct-listsearch-preview__meta">{preview.date}</p>{/if}
				{#if preview.has_score}
					<p class="ct-listsearch-preview__score">
						<Star class="size-3.5 fill-yellow-400 text-yellow-400" aria-hidden="true" />
						{#if preview.score !== null}
							<strong>{preview.score}</strong><span>/10</span>
							<span class="ct-listsearch-preview__count">({preview.score_count})</span>
						{:else}
							<span>-</span>
						{/if}
					</p>
				{/if}
			</div>
		</div>

		{#if preview.genres.length}
			<div class="ct-listsearch-preview__genres">
				{#each preview.genres as genre (genre)}<span>{genre}</span>{/each}
			</div>
		{/if}

		{#if preview.synopsis}
			<div>
				<h4 class="ct-listsearch-preview__label">{ls.synopsis}</h4>
				<p class="ct-listsearch-preview__synopsis" class:is-clamped={!expanded}>{preview.synopsis}</p>
				{#if preview.synopsis.length > 180}
					<button type="button" class="ct-listsearch-preview__more" onclick={() => (expanded = !expanded)}>
						{expanded ? ls.showLess : ls.readMore}
					</button>
				{/if}
			</div>
		{/if}

		{#if preview.details.length || preview.studios.length}
			<div class="ct-listsearch-preview__details">
				<h4 class="ct-listsearch-preview__label">{ls.detailsHeading}</h4>
				<dl>
					{#each preview.details as detail (detail.label)}
						<div>
							<dt>{detail.label}</dt>
							<dd>{detail.value}</dd>
						</div>
					{/each}
				</dl>
				{#if preview.studios.length}
					<p class="ct-listsearch-preview__studios"><span>{ls.studio}</span> {preview.studios.join(', ')}</p>
				{/if}
			</div>
		{/if}

		{#if preview.already_in_list}
			<p class="ct-listsearch-preview__state">{ls.alreadyInList}</p>
		{:else if mode === 'recommend' && preview.already_recommended}
			<div class="ct-listsearch-preview__state is-pending">
				<p>{ls.alreadyRecommended}</p>
				<small>{ls.waiting}</small>
			</div>
		{/if}

		{#if preview.already_in_list || (mode === 'recommend' && preview.already_recommended)}
			<div class="ct-listsearch-preview__actions">
				<button type="button" class="ct-listsearch-button" onclick={onclose}>{ls.close}</button>
			</div>
		{:else}
			<form class="ct-listsearch-preview__form" onsubmit={submit}>
				{#if mode === 'recommend'}
					<label class="ct-listsearch-preview__field">
						<span>{ls.note}</span>
						<textarea rows="2" maxlength="1000" placeholder={ls.notePlaceholder} bind:value={note}></textarea>
					</label>
				{/if}
				{#if failure}<p class="ct-listsearch-preview__error" role="alert">{failure}</p>{/if}
				<div class="ct-listsearch-preview__actions">
					<button type="button" class="ct-listsearch-button" onclick={onclose}>{ls.cancel}</button>
					<button type="submit" class="ct-listsearch-button is-primary" disabled={busy}>
						{#if mode === 'add'}
							<ListPlus class="size-4" aria-hidden="true" />
						{:else}
							<Plus class="size-4" aria-hidden="true" />
						{/if}
						{busy ? ls.saving : mode === 'add' ? ls.addToList : ls.recommend}
					</button>
				</div>
			</form>
		{/if}
	</div>
{/if}
