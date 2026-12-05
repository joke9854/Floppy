<script lang="ts">
	import type { Snippet } from 'svelte';

	/** The box above an account form: what went wrong, what worked, or a warning. */
	let { tone, children }: { tone: 'error' | 'success' | 'warning' | 'info'; children: Snippet } = $props();

	const role = $derived(tone === 'error' ? 'alert' : tone === 'success' ? 'status' : undefined);

	/** On a phone the pressed button can be a screen below the box. */
	function bringIntoView(node: HTMLElement) {
		if (tone === 'error') node.scrollIntoView({ block: 'nearest' });
	}
</script>

<p {role} class="ct-entrance-notice" data-tone={tone} {@attach bringIntoView}>{@render children()}</p>
