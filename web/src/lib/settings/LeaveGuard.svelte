<script lang="ts">
	import { afterNavigate, beforeNavigate, goto } from '$app/navigation';
	import { st } from './strings.ts';
	import { hasUnsaved } from './unsaved.svelte.ts';

	/**
	 * Asks before unsaved settings are lost, by a link, Back or another panel.
	 * Closing or reloading the tab shows the browser's own question instead.
	 */
	let dialog = $state<HTMLDialogElement>();
	let leave: (() => void) | null = null;
	let leaving = false;

	beforeNavigate((navigation) => {
		if (leaving || !hasUnsaved()) return;
		navigation.cancel();
		const to = navigation.to?.url;
		if (navigation.type === 'leave' || !to) return;
		const back = navigation.type === 'popstate' ? navigation.delta : undefined;
		const reload = navigation.willUnload;
		leave = () => {
			leaving = true;
			if (back) history.go(back);
			else if (reload) location.href = to.href;
			else void goto(to);
		};
		dialog?.showModal();
	});
	afterNavigate(() => {
		leaving = false;
	});

	function discard() {
		const next = leave;
		dialog?.close();
		next?.();
	}
</script>

<dialog
	class="ct-settings-dialog"
	bind:this={dialog}
	aria-labelledby="ct-leave-title"
	aria-describedby="ct-leave-text"
	onclose={() => (leave = null)}
>
	<form method="dialog">
		<div>
			<h2 id="ct-leave-title">{st.leaveTitle}</h2>
			<p id="ct-leave-text" class="ct-settings-note">{st.leaveText}</p>
		</div>
		<div class="ct-settings-actions">
			<button type="button" class="ct-settings-button" onclick={discard}>{st.discard}</button>
			<!-- svelte-ignore a11y_autofocus -->
			<button type="submit" class="ct-settings-button is-primary" autofocus>{st.keepEditing}</button>
		</div>
	</form>
</dialog>
