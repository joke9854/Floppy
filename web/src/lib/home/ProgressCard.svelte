<script lang="ts">
	import { detailLink } from '#lib/details/link.ts';
	import Check from '@lucide/svelte/icons/check';
	import type { components } from '#lib/api/client.ts';
	import { t } from '#lib/strings.ts';
	import { markWatched, type CheckOutcome, type Click } from './check.ts';
	import { fadeIn } from '#lib/media/fade.ts';

	type Card = components['schemas']['HomeInProgressCard'];

	/**
	 * An In Progress card: a 16:9 backdrop (the poster, cropped, when no
	 * backdrop is cached) with a glass progress bar that carries the times,
	 * "46m" and "20 left · 16h 40m", then the title and the episode. The check
	 * sits beside the title or on the picture, as the user chose.
	 */
	let {
		card,
		layout = 'title',
		trackTime = true,
		onsaved
	}: { card: Card; layout?: string; trackTime?: boolean; onsaved?: () => void } = $props();

	let busy = $state(false);
	let done = $state(false);
	let problem = $state<Exclude<CheckOutcome, 'saved'> | null>(null);
	// One id and time per click: a retry of the same click reuses them, a new
	// click is a new play.
	let pending: Click | null = null;

	async function check() {
		if (!card.check || busy || done) return;
		busy = true;
		problem = null;
		pending ??= { id: crypto.randomUUID(), at: new Date() };
		const outcome = await markWatched(card.check, pending, trackTime);
		busy = false;
		if (outcome === 'saved') {
			pending = null;
			done = true;
			onsaved?.();
		} else {
			problem = outcome;
		}
	}

	const episodeLabel = $derived(card.episode ? `S${card.episode.season_number} E${card.episode.episode_number}` : '');
	const left = $derived(
		[card.episodes_left && t.episodesLeft(card.episodes_left), card.time_left].filter(Boolean).join(' · ')
	);
</script>

{#snippet checkButton()}
	{#if card.check && card.episode}
		<button
			type="button"
			class={[
				'ct-check',
				layout === 'picture' ? 'ct-glass-control' : 'is-beside',
				done && 'is-done',
				busy && 'is-busy'
			]}
			aria-label={t.markWatched(card.title, card.episode.season_number, card.episode.episode_number)}
			aria-pressed={done}
			disabled={busy}
			onclick={check}
		>
			<Check class={layout === 'picture' ? 'size-5' : 'size-4.5'} strokeWidth={2.5} aria-hidden="true" />
		</button>
	{/if}
{/snippet}

<article class="ct-progress-card" data-kind={card.kind} style:--ct-progress="{card.progress_percent}%" aria-busy={busy}>
	<div class="ct-progress-frame">
		<a {...detailLink(card.url)} class="ct-progress-media" tabindex="-1" aria-hidden="true">
			{#if card.backdrop}
				<img
					alt=""
					class="ct-progress-art ct-fade-img"
					src={card.backdrop}
					width="780"
					height="439"
					loading="lazy"
					decoding="async"
					use:fadeIn
				/>
			{:else}
				<img
					alt=""
					class="ct-progress-art is-poster ct-fade-img"
					src={card.poster}
					srcset={card.poster_srcset || undefined}
					sizes={card.poster_srcset ? '320px' : undefined}
					width="342"
					height="513"
					loading="lazy"
					decoding="async"
					use:fadeIn
				/>
			{/if}
		</a>
		<span class={['ct-progress-bar ct-glass-control', layout === 'picture' && card.check && 'is-short']}>
			<span class="ct-progress-fill" aria-hidden="true"></span>
			<!-- What is left of it once started, else the episode's length. -->
			{#if card.remaining_label}
				<span>{t.timeLeft(card.remaining_label)}</span>
			{:else if card.episode?.runtime_label}
				<span aria-hidden="true">{card.episode.runtime_label}</span>
				<span class="sr-only">{t.episodeLength(card.episode.runtime_label)}</span>
			{/if}
			{#if left}
				<span class="ct-progress-left" aria-hidden="true">{left}</span>
				<span class="sr-only">{t.showLeft(card.episodes_left ?? 0, card.time_left)}</span>
			{/if}
		</span>
		{#if layout === 'picture'}{@render checkButton()}{/if}
	</div>
	<div class="ct-progress-foot">
		<div class="ct-progress-text">
			<a {...detailLink(card.url)} class="ct-progress-title">{card.title}</a>
			<span class="ct-progress-episode">
				{#if card.is_rewatch}<span class="ct-count-pill">{t.rewatch}</span>{/if}
				{#if card.episode}
					<b>{episodeLabel}</b>
					{#if card.episode.title}· {card.episode.title}{/if}
				{:else if card.year}
					{card.year}
				{/if}
			</span>
		</div>
		{#if layout === 'title'}{@render checkButton()}{/if}
	</div>
	{#if problem}
		<span class="ct-progress-episode text-error" role="status">
			{problem === 'unavailable' ? t.checkUnavailable : t.checkFailed}
		</span>
	{/if}
</article>
