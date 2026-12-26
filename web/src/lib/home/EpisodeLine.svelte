<script lang="ts">
	/**
	 * A card's second line: "S1 E6 · Pilot · 13 Nov". Only the episode's name
	 * gives way when the line is too long, so the number and the day stay.
	 */
	let { label, title, tail }: { label?: string | null; title?: string | null; tail?: string | null } = $props();
</script>

<span class="ct-episode-line">
	{#if label}<b>{label}</b>{/if}
	{#if title}<span class="ct-episode-name">{title}</span>{/if}
	{#if tail}<span>{tail}</span>{/if}
</span>
