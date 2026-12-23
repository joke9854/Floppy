<script lang="ts">
	import type { components } from '#lib/api/client.ts';
	import StatusChip from '#lib/home/StatusChip.svelte';
	import type { StatusIconStyle } from '#lib/media/status.ts';

	/** How a title's status shows on its poster: each style, drawn on two posters. */
	let { field, value = $bindable() }: { field: components['schemas']['SettingsPreferenceField']; value: string } =
		$props();

	const posters = [
		{ status: 'Completed', progress: null, from: '#a43c44', to: '#57202c' },
		{ status: 'In progress', progress: { percent: 45, paused: false }, from: '#3f6f8f', to: '#203a4f' }
	];
</script>

<fieldset class="ct-settings-rows">
	<legend class="ct-settings-field">{field.label}</legend>
	<p class="ct-settings-note">{field.note}</p>
	<div class="ct-status-options">
		{#each field.choices as option (option.value)}
			<label class="ct-settings-option is-preview">
				<span class="ct-status-preview" aria-hidden="true">
					{#each posters as poster (poster.status)}
						<span class="ct-status-preview__card">
							<span class="ct-status-demo" style:background="linear-gradient(160deg, {poster.from}, {poster.to})"
							></span>
							<StatusChip status={poster.status} progress={poster.progress} look={option.value as StatusIconStyle} />
						</span>
					{/each}
				</span>
				<span class="ct-settings-check">
					<input type="radio" name={field.name} value={option.value} bind:group={value} />
					<span>{option.label}<small>{option.hint}</small></span>
				</span>
			</label>
		{/each}
	</div>
</fieldset>

<style>
	.ct-status-options {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
		gap: 12px;
	}

	@container settings (min-width: 560px) {
		.ct-status-options {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}

	@container settings (min-width: 760px) {
		.ct-status-options {
			grid-template-columns: repeat(4, minmax(0, 1fr));
		}
	}

	.ct-status-preview {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: clamp(8px, 10%, 18px);
		height: 160px;
		padding-inline: 8px;
		border-radius: 10px;
		background-color: var(--color-page-bg);
	}

	.ct-status-preview__card {
		--ct-status-radius: 9px;

		position: relative;
		min-width: 0;
		min-height: 0;
		aspect-ratio: 2 / 3;
		flex: 0 1 76px;
	}

	.ct-status-demo {
		display: block;
		height: 100%;
		border-radius: 9px;
	}

	/* Two by two on phones, with room for one poster each. */
	@media (max-width: 639px) {
		.ct-status-preview__card + .ct-status-preview__card {
			display: none;
		}
	}
</style>
