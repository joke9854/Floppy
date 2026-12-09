<script lang="ts">
	import FileUp from '@lucide/svelte/icons/file-up';

	/**
	 * A file picker as one full-width button (the Django import modals'
	 * "Select … File"): choosing a file submits the form, so there is no
	 * separate Import button. The picked names show under it.
	 */
	let {
		label,
		accept,
		multiple = false,
		disabled = false,
		autosubmit = true,
		onpick
	}: {
		label: string;
		accept?: string;
		multiple?: boolean;
		disabled?: boolean;
		autosubmit?: boolean;
		onpick: (event: Event) => void;
	} = $props();

	let input = $state<HTMLInputElement>();
	let names = $state('');

	function changed(event: Event) {
		const files = Array.from((event.currentTarget as HTMLInputElement).files ?? []);
		names = files.map((file) => file.name).join(', ');
		onpick(event);
		if (autosubmit && files.length) queueMicrotask(() => input?.form?.requestSubmit());
	}
</script>

<div class="ct-file-button">
	<input
		bind:this={input}
		type="file"
		class="sr-only"
		tabindex="-1"
		{accept}
		{multiple}
		{disabled}
		onchange={changed}
	/>
	<button type="button" class="ct-settings-button is-primary" {disabled} onclick={() => input?.click()}>
		<FileUp class="size-4" aria-hidden="true" />{label}
	</button>
	{#if names}<small class="ct-settings-note">{names}</small>{/if}
</div>
