<script lang="ts">
	/**
	 * What a save or an action answered. The element stays on the page while
	 * it is empty: screen readers only announce changes to one they know.
	 */
	let { text, failed = false }: { text: string | undefined; failed?: boolean } = $props();
</script>

<span class={['ct-settings-status', failed && 'is-error']} role="status">{text ?? ''}</span>
