<script lang="ts">
	import CardActions from '#lib/home/CardActions.svelte';
	import StatusChip from '#lib/home/StatusChip.svelte';
	import { fadeIn } from '#lib/media/fade.ts';
	import type { DetailCard, DetailShell } from './api.ts';
	import { detailLink } from './link.ts';

	/**
	 * A poster in More Like This or a related list (a movie's collection): its
	 * status, Home's quick actions over it, and dimmed once watched.
	 */
	let {
		card,
		statuses,
		onlists,
		onchanged
	}: {
		card: DetailCard;
		statuses: NonNullable<DetailShell['tracking']>['statuses'];
		onlists: (url: string) => void;
		onchanged: (card: DetailCard) => Promise<void>;
	} = $props();

	// The picked status, until the row's own data catches up.
	let picked = $state.raw<{ for: DetailCard; status: string } | null>(null);
	const status = $derived(picked?.for === card ? picked.status : card.status);

	async function changed(value: string) {
		picked = { for: card, status: value };
		await onchanged(card);
	}
</script>

<article class={['ct-poster-card', status === 'Completed' && 'is-watched']} data-media-type={card.media_type}>
	<a {...detailLink(card.url)} class="ct-poster-link">
		<span class="ct-poster-frame">
			<img
				alt={card.title}
				class="ct-poster-img ct-fade-img"
				src={card.poster}
				srcset={card.poster_srcset || undefined}
				sizes={card.poster_srcset ? '176px' : undefined}
				width="342"
				height="513"
				loading="lazy"
				decoding="async"
				use:fadeIn
			/>
		</span>
		<StatusChip {status} />
		<span class="ct-poster-title">{card.title}</span>
		<span class="ct-poster-sub">{card.subtitle}</span>
	</a>
	{#if card.actions && statuses.length}
		<CardActions actions={card.actions} {statuses} title={card.title} {onlists} onchanged={changed} />
	{/if}
</article>
