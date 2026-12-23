<script lang="ts">
	import Save from '@lucide/svelte/icons/save';
	import { st } from './strings.ts';

	/**
	 * The save bar of a settings form: shown while something is not saved, then
	 * for a moment to say it was. It keeps its place when hidden, so nothing on
	 * the page moves. `form` is the form's id when the bar sits outside it.
	 */
	let {
		dirty,
		label,
		status = '',
		failed = false,
		busy = false,
		demo = false,
		form
	}: {
		dirty: boolean;
		label: string;
		status?: string;
		failed?: boolean;
		busy?: boolean;
		demo?: boolean;
		form?: string;
	} = $props();

	const SAVED_MS = 2500;
	let justSaved = $state(false);

	// Forms empty `status` before each save, so every answer gets here.
	$effect(() => {
		if (!status || failed) return;
		justSaved = true;
		const timer = setTimeout(() => (justSaved = false), SAVED_MS);
		return () => {
			clearTimeout(timer);
			justSaved = false;
		};
	});

	const shown = $derived(dirty || justSaved);
	const error = $derived(failed && !demo ? status : '');
	const saved = $derived(!dirty && !failed ? status : '');
	const text = $derived(demo ? st.demo : error || saved || st.unsaved);
</script>

<!-- Outside the bar, which screen readers cannot see while it is hidden. -->
<p class="sr-only" role="status">{shown ? text : ''}</p>
<div class={['ct-settings-savebar', shown && 'is-shown', dirty && 'is-dirty']}>
	<span class="ct-settings-savebar__dot" aria-hidden="true"></span>
	<p aria-hidden="true">
		<b class={[error && 'is-error']}>{text}</b>
		{#if text === st.unsaved}<small>{st.saveToApply}</small>{/if}
	</p>
	<button type="submit" {form} class="ct-settings-button is-primary" disabled={busy || demo || !dirty}>
		<Save class="size-4" aria-hidden="true" />{label}
	</button>
</div>
