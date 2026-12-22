<script lang="ts">
	import type { components } from '#lib/api/client.ts';

	/** One preference, as a switch or a list; its value is the string the form posts. */
	let { field, value = $bindable() }: { field: components['schemas']['SettingsPreferenceField']; value: string } =
		$props();
</script>

<div class={['ct-settings-pref', field.kind === 'switch' && 'is-switch']}>
	<span><label for="pref-{field.name}">{field.label}</label><small>{field.note}</small></span>
	{#if field.kind === 'switch'}
		<input
			id="pref-{field.name}"
			class="ct-switch"
			type="checkbox"
			role="switch"
			checked={value === '1'}
			onchange={(event) => (value = event.currentTarget.checked ? '1' : '0')}
		/>
	{:else}
		<select id="pref-{field.name}" class="ct-settings-select" bind:value>
			{#each field.choices as choice (choice.value)}
				<option value={choice.value}>{choice.label}{choice.hint ? ` — ${choice.hint}` : ''}</option>
			{/each}
		</select>
	{/if}
</div>
