<script lang="ts">
	import type { components } from '#lib/api/client.ts';

	/** One preference, as a switch or a list; its value is the string the form posts. */
	let { field, value = $bindable() }: { field: components['schemas']['SettingsPreferenceField']; value: string } =
		$props();
	const id = $derived(`pref-${field.name}`);
</script>

{#if field.kind === 'switch'}
	<!-- The whole row turns the switch; its name stays the label alone. -->
	<label class="ct-settings-pref is-switch">
		<span><b id="{id}-label">{field.label}</b><small id="{id}-note">{field.note}</small></span>
		<input
			{id}
			class="ct-switch"
			type="checkbox"
			role="switch"
			aria-labelledby="{id}-label"
			aria-describedby="{id}-note"
			checked={value === '1'}
			onchange={(event) => (value = event.currentTarget.checked ? '1' : '0')}
		/>
	</label>
{:else}
	<div class="ct-settings-pref">
		<span><label for={id}>{field.label}</label><small id="{id}-note">{field.note}</small></span>
		<select {id} class="ct-settings-select" aria-describedby="{id}-note" bind:value>
			{#each field.choices as choice (choice.value)}
				<option value={choice.value}>{choice.label}{choice.hint ? ` — ${choice.hint}` : ''}</option>
			{/each}
		</select>
	</div>
{/if}
