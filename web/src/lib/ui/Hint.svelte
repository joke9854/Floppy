<script lang="ts">
	import Info from '@lucide/svelte/icons/info';
	import './hint.css';

	/**
	 * The page's ⓘ: a small button whose note shows on hover or focus, and
	 * stays open on a tap (phones have no hover) until the next tap.
	 */
	let { text, label = 'More info', end = false }: { text: string; label?: string; end?: boolean } = $props();

	let open = $state(false);
</script>

<span class={['ct-hint', open && 'is-open', end && 'is-end']}>
	<button
		type="button"
		aria-label={label}
		aria-expanded={open}
		onclick={() => (open = !open)}
		onblur={() => (open = false)}
	>
		<Info class="size-3.5" aria-hidden="true" />
	</button>
	<span class="ct-hint__note" role="tooltip">{text}</span>
</span>
