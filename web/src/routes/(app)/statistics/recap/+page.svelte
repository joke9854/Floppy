<script lang="ts">
	import '#lib/statistics/recap.css';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import { BASE } from '#lib/paths.ts';
	import { drawRecap, entryMeta, rc, saveRecap } from '#lib/statistics/recap.ts';
	import type { PageProps } from './$types';

	/**
	 * The Monthly recap (P4-O3), as the Django page (app/statistics_recap.html):
	 * the month with its neighbours, the card (total time, plays, the top five
	 * per type), the still-counting note, and Save image, which draws the card
	 * on a canvas as the page's statisticsRecap.js does.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);
	const recap = $derived(screen.recap);
	const here = `${BASE}/statistics/recap`;
	let card = $state<HTMLElement>();

	function save() {
		if (!card) return;
		// The rendered card's colours, so the image matches the theme.
		const colour = (selector: string) => getComputedStyle(card!.querySelector(selector)!).color;
		const canvas = drawRecap(recap, {
			background: getComputedStyle(card).backgroundColor,
			text: colour('.ct-recap-total'),
			muted: colour('.ct-recap-caption'),
			accent: colour('.ct-recap-eyebrow'),
			font: getComputedStyle(document.body).fontFamily
		});
		saveRecap(canvas, `floppy-recap-${recap.month}.png`, recap.month_label);
	}
</script>

<svelte:head><title>{rc.pageTitle(recap.month_label)}</title></svelte:head>

<main class="px-5 pt-6 pb-28 md:px-8 md:pt-8">
	<div class="ct-recap-page">
		<nav class="ct-recap-nav" aria-label={rc.month}>
			<a href="{here}?month={screen.previous_month}" class="ct-recap-step" aria-label={rc.previous}>
				<ChevronLeft class="size-6" aria-hidden="true" />
			</a>
			<h1 class="ct-recap-heading">{recap.month_label}</h1>
			{#if screen.next_month}
				<a href="{here}?month={screen.next_month}" class="ct-recap-step" aria-label={rc.next}>
					<ChevronRight class="size-6" aria-hidden="true" />
				</a>
			{:else}
				<span class="ct-recap-step" aria-hidden="true"></span>
			{/if}
		</nav>

		{#if screen.counting}
			<p class="ct-recap-caption" role="status">{rc.counting}</p>
		{/if}
		<article class="ct-recap-card" bind:this={card}>
			<p class="ct-recap-eyebrow">{rc.eyebrow}</p>
			<p class="ct-recap-total">{recap.total_time}</p>
			<p class="ct-recap-caption">{rc.caption}</p>
			{#if recap.plays.length}
				<dl class="ct-recap-plays">
					{#each recap.plays as play (play.media_type)}
						<div>
							<dt>{play.label}</dt>
							<dd>{play.count}</dd>
						</div>
					{/each}
				</dl>
			{/if}
			{#each recap.top as section (section.label)}
				<section class="ct-recap-top">
					<h2>{rc.top(section.label)}</h2>
					<ol>
						{#each section.entries as entry, index (index)}
							<li>
								<span class="ct-recap-title">{entry.title}</span>
								<span class="ct-recap-meta">{entryMeta(entry)}</span>
							</li>
						{/each}
					</ol>
				</section>
			{:else}
				{#if !screen.counting}
					<p class="ct-recap-empty">{rc.empty}</p>
				{/if}
			{/each}
		</article>

		<div class="ct-recap-actions">
			<button type="button" class="ct-recap-save" onclick={save}>{rc.save}</button>
			<a href="{BASE}/statistics" class="ct-recap-back">{rc.all}</a>
		</div>
	</div>
</main>
