<script lang="ts">
	/**
	 * Five stars filled to `value` out of `max` in the type's colour (the
	 * page's Average Rating rows), grey behind.
	 */
	let { value, max, color }: { value: number; max: number; color: string } = $props();

	const percent = $derived(Math.max(0, Math.min(100, (value / (max || 1)) * 100)));
	const STAR = '12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2';
</script>

{#snippet row()}
	{#each [0, 1, 2, 3, 4] as index (index)}
		<svg viewBox="0 0 24 24" fill="currentColor"><polygon points={STAR} /></svg>
	{/each}
{/snippet}

<span class="ct-stars" role="img" aria-label="{value.toFixed(1)} / {max}">
	<span class="ct-stars__back">{@render row()}</span>
	<span class="ct-stars__fill" style:width="{percent}%" style:color>{@render row()}</span>
</span>
