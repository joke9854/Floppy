<script lang="ts">
	import { detailLink } from '#lib/details/link.ts';
	import type { components } from '#lib/api/client.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import CardActions from './CardActions.svelte';
	import EpisodeLine from './EpisodeLine.svelte';
	import StatusChip from './StatusChip.svelte';

	type Card = components['schemas']['HomeRecentCard'];
	type Choice = components['schemas']['HomeStatusChoice'];

	/**
	 * A Recently Watched card: a wide picture (the episode's still, a movie's
	 * landscape poster; the poster, cropped, when there is none), the title,
	 * the episode and when it was watched, and the status menu and custom
	 * lists over the picture. It shows no progress: In Progress does.
	 */
	let {
		card,
		statuses,
		onlists,
		onchanged
	}: {
		card: Card;
		statuses: Choice[];
		onlists: (url: string) => void;
		onchanged: () => void;
	} = $props();

	const srcset = $derived(card.landscape ? card.landscape_srcset : card.poster_srcset);
</script>

<article class="ct-poster-card is-landscape" data-media-type={card.media_type}>
	<a {...detailLink(card.url)} class="ct-poster-link">
		<span class="ct-poster-frame">
			<img
				alt={card.title}
				class={['ct-poster-img ct-fade-img', !card.landscape && 'is-poster']}
				src={card.landscape ?? card.poster}
				srcset={srcset || undefined}
				sizes={srcset ? '(min-width: 1024px) 272px, 232px' : undefined}
				width="500"
				height={card.landscape ? 281 : 750}
				loading="lazy"
				decoding="async"
				use:fadeIn
			/>
		</span>
		<StatusChip status={card.status} />
		<span class="ct-poster-title">{card.title}</span>
		<span class="ct-poster-sub">
			<EpisodeLine label={card.episode_label} title={card.episode_title} tail={card.subtitle} />
		</span>
	</a>
	<CardActions actions={card.actions} {statuses} title={card.title} {onlists} {onchanged} />
</article>
