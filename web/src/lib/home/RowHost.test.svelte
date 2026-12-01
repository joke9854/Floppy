<script lang="ts">
	import '#lib/styles/cards.css';
	import Row from './Row.svelte';
</script>

<h2 id="row-title">Row</h2>
<div style="width: 400px">
	<Row labelledby="row-title">
		{#each { length: 8 } as _, index (index)}
			<article class="ct-poster-card" style="flex: 0 0 150px">
				<span class="ct-poster-frame" style="display: block; height: 200px">Card {index}</span>
			</article>
		{/each}
	</Row>
</div>
