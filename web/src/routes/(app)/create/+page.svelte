<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/create/create.css';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import ChevronUp from '@lucide/svelte/icons/chevron-up';
	import CircleX from '@lucide/svelte/icons/circle-x';
	import Clapperboard from '@lucide/svelte/icons/clapperboard';
	import ImageIcon from '@lucide/svelte/icons/image';
	import LayoutGrid from '@lucide/svelte/icons/layout-grid';
	import Save from '@lucide/svelte/icons/save';
	import { djangoForm } from '#lib/csrf.ts';
	import ParentSearch from '#lib/create/ParentSearch.svelte';
	import {
		defaultProgress,
		emptyState,
		fieldsFor,
		formFields,
		missingParent,
		progressLabel,
		type CreateState
	} from '#lib/create/form.ts';
	import { cr } from '#lib/create/strings.ts';
	import { MEDIA_ICONS } from '#lib/shell/nav.ts';
	import type { PageProps } from './$types';

	/**
	 * Create Custom Entry (P4-M3a), as the Django page (app/create_entry.html):
	 * the media type buttons, the fields each type shows, the parent show and
	 * season searches, the image preview. It posts the page's own form to the
	 * Django view, which answers JSON; a save says so and starts a new form,
	 * as the page's reload does.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);

	// svelte-ignore state_referenced_locally
	let form = $state<CreateState>(emptyState(data.screen.statuses));
	let formKey = $state(0);
	let busy = $state(false);
	let failure = $state('');
	let notice = $state('');
	let imageFailed = $state(false);
	let noticeTimer: ReturnType<typeof setTimeout> | undefined;

	const shown = $derived(fieldsFor(form.mediaType));
	const isGame = $derived(form.mediaType === 'game');

	function pickType(value: string) {
		form.mediaType = value;
		form.progress = defaultProgress(value);
		failure = '';
	}

	function step(event: MouseEvent, key: 'seasonNumber' | 'episodeNumber' | 'score' | 'progress', up: boolean) {
		const input = (event.currentTarget as HTMLElement).closest('.ct-create-number')?.querySelector('input');
		if (!input) return;
		if (up) input.stepUp();
		else input.stepDown();
		form[key] = input.value;
	}

	function say(message: string) {
		notice = message;
		clearTimeout(noticeTimer);
		noticeTimer = setTimeout(() => (notice = ''), 4000);
	}

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		failure = '';
		const missing = missingParent(form);
		if (missing) {
			failure = missing === 'tv' ? cr.needShow : cr.needSeason;
			return;
		}
		busy = true;
		try {
			const response = await djangoForm('/create', formFields(form), { json: true });
			const body = (await response.json().catch(() => null)) as
				| { saved: boolean; message?: string; error?: string }
				| null;
			if (!response.ok || !body?.saved) {
				failure = body?.error || cr.failed;
				return;
			}
			say(body.message ?? '');
			form = emptyState(screen.statuses);
			imageFailed = false;
			formKey++;
		} catch {
			failure = cr.failed;
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>{cr.pageTitle}</title></svelte:head>

{#snippet number(key: 'seasonNumber' | 'episodeNumber' | 'score', id: string, attrs: { min: number; max: number; placeholder?: string })}
	<div class="ct-create-number">
		<input
			{id}
			type="number"
			min={attrs.min}
			max={attrs.max}
			step={key === 'score' ? 'any' : 1}
			placeholder={attrs.placeholder}
			bind:value={() => form[key], (value) => (form[key] = value == null ? '' : String(value))}
		/>
		<div class="ct-create-number__steps">
			<button type="button" aria-label={cr.increase} onclick={(event) => step(event, key, true)}>
				<ChevronUp class="size-3.5" aria-hidden="true" />
			</button>
			<button type="button" aria-label={cr.decrease} onclick={(event) => step(event, key, false)}>
				<ChevronDown class="size-3.5" aria-hidden="true" />
			</button>
		</div>
	</div>
{/snippet}

<main class="ct-create mx-auto max-w-4xl px-5 pt-6 pb-28 md:px-8 md:pt-8">
	<div class="ct-create__head">
		<h1 class="ct-page-title">{cr.title}</h1>
		<p class="ct-create__sub">{cr.sub}</p>
	</div>

	{#key formKey}
		<form class="ct-create__card" onsubmit={submit} novalidate>
			<div class="ct-create-field">
				<span id="ct-create-type">{cr.mediaType}</span>
				<div class="ct-create-types" role="group" aria-labelledby="ct-create-type">
					{#each screen.media_types as type (type.value)}
						{@const Icon = MEDIA_ICONS[type.value] ?? (type.value === 'episode' ? Clapperboard : LayoutGrid)}
						<button
							type="button"
							class="ct-create-type"
							aria-pressed={form.mediaType === type.value}
							onclick={() => pickType(type.value)}
						>
							<Icon class="size-5 shrink-0" aria-hidden="true" />
							<span>{type.label}</span>
						</button>
					{/each}
				</div>
			</div>

			{#if shown.has('title')}
				<div class="ct-create-field">
					<label for="ct-create-title">{cr.titleField}</label>
					<input id="ct-create-title" type="text" placeholder={cr.titlePlaceholder} bind:value={form.title} />
				</div>
			{/if}

			{#if shown.has('parentShow')}
				<ParentSearch
					kind="tv"
					id="ct-create-parent-tv"
					label={cr.parentShow}
					placeholder={cr.parentShowPlaceholder}
					bind:value={form.parentTv}
				/>
			{/if}

			{#if shown.has('seasonNumber')}
				<div class="ct-create-field">
					<label for="ct-create-season">{cr.seasonNumber}</label>
					{@render number('seasonNumber', 'ct-create-season', { min: 1, max: 999 })}
				</div>
			{/if}

			{#if shown.has('parentSeason')}
				<ParentSearch
					kind="season"
					id="ct-create-parent-season"
					label={cr.parentSeason}
					placeholder={cr.parentSeasonPlaceholder}
					bind:value={form.parentSeason}
				/>
			{/if}

			{#if shown.has('episodeNumber')}
				<div class="ct-create-field">
					<label for="ct-create-episode">{cr.episodeNumber}</label>
					{@render number('episodeNumber', 'ct-create-episode', { min: 1, max: 999 })}
				</div>
			{/if}

			<div class="ct-create-field">
				<label for="ct-create-image">{cr.image}</label>
				<div class="ct-create-image">
					<input
						id="ct-create-image"
						type="url"
						placeholder={cr.imagePlaceholder}
						value={form.image}
						oninput={(event) => {
							form.image = event.currentTarget.value.trim();
							imageFailed = false;
						}}
					/>
					<div class="ct-create-image__preview">
						{#if form.image && !imageFailed}
							<img src={form.image} alt={cr.preview} onerror={() => (imageFailed = true)} />
						{:else if form.image}
							<CircleX class="size-8 text-red-500" aria-hidden="true" />
						{:else}
							<ImageIcon class="size-8 text-muted" aria-hidden="true" />
						{/if}
					</div>
				</div>
			</div>

			{#if shown.has('score')}
				<div class="ct-create-field">
					<label for="ct-create-score">{cr.score}</label>
					{@render number('score', 'ct-create-score', {
						min: 0,
						max: screen.score_max,
						placeholder: `0-${screen.score_max}`
					})}
				</div>
			{/if}

			{#if shown.has('progress')}
				<div class="ct-create-field">
					<label for="ct-create-progress">{progressLabel(form.mediaType)}</label>
					{#if isGame}
						<input
							id="ct-create-progress"
							type="text"
							placeholder={cr.gamePlaceholder}
							bind:value={form.progress}
						/>
					{:else}
						<div class="ct-create-number">
							<input
								id="ct-create-progress"
								type="number"
								min="0"
								max="99999"
								bind:value={() => form.progress, (value) => (form.progress = value == null ? '' : String(value))}
							/>
							<div class="ct-create-number__steps">
								<button type="button" aria-label={cr.increase} onclick={(event) => step(event, 'progress', true)}>
									<ChevronUp class="size-3.5" aria-hidden="true" />
								</button>
								<button type="button" aria-label={cr.decrease} onclick={(event) => step(event, 'progress', false)}>
									<ChevronDown class="size-3.5" aria-hidden="true" />
								</button>
							</div>
						</div>
					{/if}
				</div>
			{/if}

			{#if shown.has('status')}
				<div class="ct-create-field">
					<label for="ct-create-status">{cr.status}</label>
					<div class="ct-create-select">
						<select id="ct-create-status" bind:value={form.status}>
							{#each screen.statuses as status (status.value)}
								<option value={status.value}>{status.label}</option>
							{/each}
						</select>
						<ChevronDown class="ct-create-select__icon" aria-hidden="true" />
					</div>
				</div>
			{/if}

			{#if shown.has('startDate')}
				<div class="ct-create-field">
					<label for="ct-create-start">{cr.startDate}</label>
					<input id="ct-create-start" type="date" bind:value={form.startDate} />
				</div>
			{/if}

			{#if shown.has('endDate')}
				<div class="ct-create-field">
					<label for="ct-create-end">{cr.endDate}</label>
					<input id="ct-create-end" type="date" bind:value={form.endDate} />
				</div>
			{/if}

			{#if shown.has('notes')}
				<div class="ct-create-field">
					<label for="ct-create-notes">{cr.notes}</label>
					<textarea id="ct-create-notes" rows="4" placeholder={cr.notesPlaceholder} bind:value={form.notes}></textarea>
				</div>
			{/if}

			{#if shown.has('synopsis')}
				<div class="ct-create-field">
					<label for="ct-create-synopsis">{cr.description}</label>
					<textarea
						id="ct-create-synopsis"
						rows="4"
						placeholder={cr.descriptionPlaceholder}
						bind:value={form.synopsis}
					></textarea>
				</div>
			{/if}

			{#if failure}
				<p class="ct-create__error" role="alert">{failure}</p>
			{/if}

			<div>
				<button type="submit" class="ct-create__submit" disabled={busy}>
					<Save class="size-4" aria-hidden="true" />
					{busy ? cr.saving : cr.submit}
				</button>
			</div>
		</form>
	{/key}
</main>

{#if notice}
	<p class="ct-create-notice" role="status">{notice}</p>
{/if}
