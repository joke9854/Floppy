<script lang="ts">
	import SlidersHorizontal from '@lucide/svelte/icons/sliders-horizontal';
	import { detailHref } from '#lib/shell/nav.ts';
	import { ls } from './strings.ts';
	import type { ListCard } from './types.ts';
	import { fadeIn } from '#lib/media/fade.ts';

	/**
	 * A list card (ct_list_card.html): a strip of the first four posters, the
	 * name (the list's page), "N items · Shared · N% completed", and Edit for
	 * lists the user can edit. The list's page is the web's (P4-I2), so is a
	 * profile's (P4-P3), which has no Edit.
	 */
	let { card, onedit }: { card: ListCard; onedit?: (card: ListCard) => void } = $props();
	const href = $derived(detailHref(card.href));
</script>

<article class="ct-list-card">
	<a {href} class="ct-list-card__cover" tabindex="-1" aria-hidden="true">
		{#each card.covers as poster, index (index)}
			<img class="ct-fade-img" src={poster} alt="" loading="lazy" decoding="async" use:fadeIn />
		{:else}
			<span class="ct-list-card__blank"></span>
		{/each}
	</a>
	{#if card.can_edit}
		<button
			type="button"
			class="ct-list-card__edit"
			title={ls.editList}
			aria-label={ls.editNamed(card.name)}
			onclick={() => onedit?.(card)}
		>
			<SlidersHorizontal class="size-4" aria-hidden="true" />
		</button>
	{/if}
	<a {href} class="ct-list-card__title">
		{card.name}
	</a>
	<p class="ct-list-card__meta">{card.meta}</p>
	{#if card.watched}<p class="ct-list-card__meta">{card.watched}</p>{/if}
</article>
