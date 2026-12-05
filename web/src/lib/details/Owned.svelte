<script lang="ts">
	import './owned.css';
	import Plus from '@lucide/svelte/icons/plus';
	import type { components } from '#lib/api/client.ts';
	import { dt } from './strings.ts';

	type Collection = components['schemas']['DetailCollection'];

	/** The Collection section (detail_collection_section.html): counts, owned copies, "+" for another. */
	let { collection, onadd }: { collection: Collection; onadd?: () => void } = $props();
</script>

<section aria-labelledby="ct-collection-title">
	<div class="ct-row-head">
		<h2 class="ct-row-title" id="ct-collection-title">{dt.collection}</h2>
		{#if onadd}
			<button type="button" class="ct-owned-add" aria-label={dt.addCollection} title={dt.addCollection} onclick={onadd}>
				<Plus class="size-4" aria-hidden="true" />
			</button>
		{/if}
	</div>
	{#if collection.stats.length}
		<dl class="ct-info-grid">
			{#each collection.stats as row (row.label)}
				<div>
					<dt>{row.label}</dt>
					<dd>{row.value}</dd>
				</div>
			{/each}
		</dl>
	{/if}
	{#if collection.entries.length}
		<ul class="ct-owned">
			{#each collection.entries as entry, index (index)}
				<li class="ct-owned__copy">
					<span class="min-w-0">
						{#each entry.lines as line, at (at)}<span class="ct-owned__line">{line}</span>{/each}
					</span>
					{#if entry.date}<span class="ct-owned__date">{entry.date}</span>{/if}
				</li>
			{/each}
		</ul>
	{/if}
</section>
