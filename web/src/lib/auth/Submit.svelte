<script lang="ts">
	import LoaderCircle from '@lucide/svelte/icons/loader-circle';
	import type { HTMLButtonAttributes } from 'svelte/elements';

	/** An account form's button; while `busy` it shows a spinner and says what it is doing. */
	let {
		label,
		busyLabel,
		busy = false,
		quiet = false,
		...rest
	}: HTMLButtonAttributes & { label: string; busyLabel: string; busy?: boolean; quiet?: boolean } = $props();
</script>

<button type="submit" class={['ct-entrance-submit ct-focus', quiet && 'is-quiet', busy && 'is-busy']} {...rest}>
	{#if busy}<LoaderCircle class="size-5 animate-spin" aria-hidden="true" />{busyLabel}{:else}{label}{/if}
</button>
