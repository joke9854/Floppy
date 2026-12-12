<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/episodeorder/episodeorder.css';
	import { invalidateAll } from '$app/navigation';
	import { djangoForm } from '#lib/csrf.ts';
	import { playTime } from '#lib/details/media.ts';
	import {
		applyFields,
		episodeLabel,
		initialChoices,
		type OrderPreview,
		type WatchChoice
	} from '#lib/episodeorder/form.ts';
	import { eo } from '#lib/episodeorder/strings.ts';
	import { detailHref } from '#lib/shell/nav.ts';
	import type { PageProps } from './$types';

	/**
	 * A tracked show's Episode ordering (P4-P1), as the Django page
	 * (app/episode_ordering.html): the orders its providers offer, a preview
	 * of one with each viewing's proposed destination, and Apply. Preview and
	 * Apply post the page's own form to the Django view, which answers JSON.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);

	let preview = $state<OrderPreview | null>(null);
	let choices = $state<Record<number, WatchChoice>>({});
	// What a running post is doing: a preview asks the provider for every season, which takes a while.
	let busy = $state('');
	let failure = $state('');
	let notice = $state('');

	async function post(fields: Record<string, string | string[]>, working: string) {
		busy = working;
		failure = '';
		notice = '';
		try {
			const response = await djangoForm(screen.form_url, fields, { json: true });
			const answer = response.headers.get('content-type')?.includes('application/json') ? await response.json() : null;
			if (!answer) {
				failure = eo.failed;
				return null;
			}
			if (!answer.saved) failure = answer.error || eo.failed;
			return answer.saved ? answer : null;
		} catch {
			failure = eo.failed;
			return null;
		} finally {
			busy = '';
		}
	}

	async function showPreview(provider: string, key: string) {
		const answer = await post({ provider, key }, eo.loading);
		if (!answer) return;
		preview = answer.preview as OrderPreview;
		choices = initialChoices(preview);
	}

	async function apply(event: SubmitEvent) {
		event.preventDefault();
		if (!preview) return;
		const answer = await post(applyFields(preview, choices), eo.applying);
		if (!answer) return;
		preview = null;
		notice = answer.message;
		await invalidateAll();
	}

	function cancel() {
		preview = null;
		failure = '';
	}

	function pickEpisodes(id: number, select: HTMLSelectElement) {
		choices[id].episodes = Array.from(select.selectedOptions, (option) => option.value);
	}

	function dateText(value: string | null): string {
		return value ? playTime(value) : '—';
	}
</script>

<svelte:head><title>{eo.pageTitle(screen.title)}</title></svelte:head>

<main class="px-4 pt-6 pb-28 md:px-8 md:pt-8">
	<div class="ct-order">
		<header>
			<h1 class="ct-page-title">{eo.title}</h1>
			<p class="ct-order__show"><a href={detailHref(screen.show_url)}>{screen.title}</a></p>
			<p class="ct-order__muted">{eo.currentOrder} {screen.current_order}</p>
			<p class="mt-2">{eo.intro}</p>
		</header>

		{#if busy}<p class="ct-order__muted" role="status">{busy}</p>{/if}
		{#if notice}<p class="ct-order__notice" role="status">{notice}</p>{/if}
		{#if failure}<p class="ct-order__alert" role="alert">{failure}</p>{/if}
		{#each screen.provider_errors as providerError (providerError)}
			<p role="status">{providerError}</p>
		{/each}

		{#if !preview}
			<div class="ct-order__choices">
				{#each screen.orders as choice (`${choice.provider}:${choice.key}`)}
					<div class="ct-order__choice">
						<span>{choice.label}</span>
						<button
							type="button"
							class="ct-order__button ct-glass-control"
							disabled={!!busy}
							onclick={() => showPreview(choice.provider, choice.key)}
						>
							{eo.preview}
						</button>
					</div>
				{:else}
					<p>{eo.noOrders}</p>
				{/each}
			</div>
		{:else}
			<h2 class="ct-order__heading">{preview.order.label}</h2>
			<details class="ct-order__box">
				<summary>{eo.previewEpisodes(preview.episodes.length)}</summary>
				<ol class="ct-order__episodes">
					{#each preview.episodes as episode (episode.provider_episode_id)}
						<li>{episodeLabel(episode)}</li>
					{/each}
				</ol>
			</details>
			<form class="ct-order" onsubmit={apply}>
				<p>{eo.explain}</p>
				{#each preview.watches as watch (watch.id)}
					<fieldset class="ct-order__box ct-order__watch">
						<legend>{eo.viewing(watch.title, watch.id)}</legend>
						<p>
							{eo.dates}
							{dateText(watch.start_date)} – {dateText(watch.end_date)} · {eo.score}
							{watch.score ?? '—'} · {watch.status}
						</p>
						{#if watch.notes}<p>{watch.notes}</p>{/if}
						<label for="episodes_{watch.id}">{eo.destination}</label>
						<select
							id="episodes_{watch.id}"
							multiple
							size="5"
							onchange={(event) => pickEpisodes(watch.id, event.currentTarget)}
						>
							{#each preview.episodes as episode (episode.provider_episode_id)}
								<option
									value={episode.provider_episode_id}
									selected={choices[watch.id]?.episodes.includes(episode.provider_episode_id)}
								>
									{episodeLabel(episode)}
								</option>
							{/each}
						</select>
						<label for="combine_{watch.id}">{eo.combine}</label>
						<select id="combine_{watch.id}" bind:value={choices[watch.id].combine}>
							<option value={watch.id}>{eo.keepSeparate}</option>
							{#each preview.watches as other (other.id)}
								{#if other.id !== watch.id}
									<option value={other.id}>
										#{other.id} — {other.title} ({other.end_date ? dateText(other.end_date) : eo.undated})
									</option>
								{/if}
							{/each}
						</select>
						<label class="ct-order__check">
							<input type="checkbox" bind:checked={choices[watch.id].archive} />
							{eo.archive}
						</label>
					</fieldset>
				{:else}
					<p>{eo.noHistory}</p>
				{/each}
				<div class="ct-order__actions">
					<button type="submit" class="ct-order__button ct-order__button--primary" disabled={!!busy}>{eo.apply}</button>
					<button type="button" class="ct-order__button ct-glass-control" onclick={cancel}>{eo.cancel}</button>
				</div>
			</form>
		{/if}
	</div>
</main>
