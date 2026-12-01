<script lang="ts">
	import type { Component, Snippet } from 'svelte';

	/**
	 * Dialog.svelte, fetched the first time it opens (bundle budget): the shell's
	 * phone sheets would otherwise put bits-ui's dialog on every page.
	 */
	type Props = {
		open?: boolean;
		title: string;
		description?: string;
		sheet?: boolean;
		closeLabel?: string;
		wide?: boolean;
		hideTitle?: boolean;
		children: Snippet;
	};
	let { open = $bindable(false), ...rest }: Props = $props();

	let Loaded = $state<Component<Props, object, 'open'> | null>(null);

	$effect(() => {
		if (open && !Loaded) {
			import('./Dialog.svelte').then(
				(module) => {
					Loaded = module.default;
				},
				// Offline or a stale deploy: let the next tap try again.
				() => (open = false)
			);
		}
	});
</script>

{#if Loaded}
	<Loaded bind:open {...rest} />
{/if}
