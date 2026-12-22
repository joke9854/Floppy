<script lang="ts">
	import X from '@lucide/svelte/icons/x';
	import type { DiscoverActions } from './actions.svelte.ts';
	import { dc } from './strings.ts';

	/** What the last quick action did, with its Undo. */
	let { actions }: { actions: DiscoverActions } = $props();
</script>

{#if actions.toast}
	<div class="ct-discover-toast" role="status">
		<p>{actions.toast.message}</p>
		{#if actions.toast.undo}
			{@const token = actions.toast.undo}
			{@const key = actions.toast.key}
			<button type="button" class="ct-discover-toast__undo" onclick={() => actions.undo(token, key)}>{dc.undo}</button>
		{/if}
		<button type="button" class="ct-discover-toast__close" aria-label={dc.dismiss} onclick={() => actions.dismiss()}>
			<X class="size-4" aria-hidden="true" />
		</button>
	</div>
{/if}
