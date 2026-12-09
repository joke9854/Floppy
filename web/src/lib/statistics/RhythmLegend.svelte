<script lang="ts">
	import { RHYTHM_TIERS, rhythmFill, rhythmRadius } from './charts.ts';

	/** Activity Rhythm's Low-High legend, at the top right of its card. */
	const tiers = Array.from({ length: RHYTHM_TIERS }, (_, index) => index + 1);
</script>

<div class="ct-rhythm__legend" aria-hidden="true">
	<span>Low</span>
	{#each tiers as tier (tier)}
		<i
			style:width="{rhythmRadius(tier) * 2}px"
			style:height="{rhythmRadius(tier) * 2}px"
			style:background={rhythmFill(tier)}
		></i>
	{/each}
	<span>High</span>
</div>
