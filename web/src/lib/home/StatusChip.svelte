<script lang="ts">
	import { STATUS_LOOKS } from '#lib/media/status.ts';

	/**
	 * A poster card's status, as the Library's badge: the state's icon in white
	 * on a filled circle in its colour, over the poster's top-left corner.
	 */
	let { status }: { status: string } = $props();

	const state = $derived(STATUS_LOOKS[status]);
</script>

{#if state}
	<span class="ct-status-badge" data-status={state.slug} title={status}>
		<state.icon class="size-[13px]" strokeWidth={2.5} aria-hidden="true" />
		<span class="sr-only">{status}</span>
	</span>
{/if}

<style>
	/*
	 * A poster's status: a filled circle in the state's colour with its icon in
	 * white, top-left (the Library's badge, on every poster card).
	 */
	.ct-status-badge {
		position: absolute;
		top: 8px;
		left: 8px;
		display: grid;
		width: 26px;
		height: 26px;
		place-items: center;
		border-radius: 999px;
		background-color: var(--color-surface-strong);
		box-shadow:
			0 0 0 1.5px rgb(255 255 255 / 85%),
			0 3px 8px rgb(0 0 0 / 35%);
		color: #fff;
		pointer-events: none;
	}

	.ct-status-badge[data-status='completed'] {
		background-color: var(--color-ct-completed);
	}

	.ct-status-badge[data-status='in-progress'] {
		background-color: var(--color-ct-watching);
	}

	.ct-status-badge[data-status='planning'] {
		background-color: var(--color-ct-planned);
		color: #1c1a17;
	}

	.ct-status-badge[data-status='paused'] {
		background-color: var(--color-ct-paused);
	}

	.ct-status-badge[data-status='dropped'] {
		background-color: var(--color-ct-dropped);
	}
</style>
