<script lang="ts">
	import { detailLink } from '#lib/details/link.ts';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import type { components } from '#lib/api/client.ts';
	import { t } from '#lib/strings.ts';
	import { weekday, dayOfMonth } from './dates.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import EpisodeLine from './EpisodeLine.svelte';

	type Release = components['schemas']['HomeRelease'];

	/** One release in Airing This Week: day, poster, title, "S2 E5 · Pilot · 21:00", tag. */
	let { release }: { release: Release } = $props();
</script>

<li>
	<a {...detailLink(release.url)} class="ct-airing-row">
		<span class={['ct-airing-day', release.is_today && 'is-today']}>
			<span>{weekday(release.day)}</span>
			<strong>{dayOfMonth(release.day)}</strong>
		</span>
		<img
			alt=""
			class="ct-airing-poster ct-fade-img"
			src={release.poster}
			width="50"
			height="75"
			loading="lazy"
			decoding="async"
			use:fadeIn
		/>
		<span class="ct-airing-text">
			<span class="ct-airing-title">{release.title}</span>
			<span class="ct-airing-sub">
				<EpisodeLine label={release.label} title={release.episode_title} tail={release.time} />
			</span>
		</span>
		{#if release.tag === 'finale'}
			<span class="ct-airing-tag">{t.finale}</span>
		{:else if release.tag === 'premiere'}
			<span class="ct-airing-tag is-premiere">{t.premiere}</span>
		{/if}
		<ChevronRight class="ct-airing-chevron size-4" aria-hidden="true" />
	</a>
</li>
