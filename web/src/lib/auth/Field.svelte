<script lang="ts">
	import Eye from '@lucide/svelte/icons/eye';
	import EyeOff from '@lucide/svelte/icons/eye-off';
	import type { HTMLInputAttributes } from 'svelte/elements';
	import { at } from './strings.ts';

	/** One row of the account pages' joined field box; a password row has a button that shows it. */
	let {
		label,
		error = '',
		type = 'text',
		value = $bindable(''),
		...rest
	}: Omit<HTMLInputAttributes, 'type'> & {
		label: string;
		error?: string;
		type?: 'text' | 'password';
		value?: string;
	} = $props();

	const id = $props.id();
	let shown = $state(false);
</script>

<div class="ct-entrance-field" class:is-password={type === 'password'}>
	<label for={id}>{label}</label>
	<input
		{id}
		type={shown ? 'text' : type}
		autocapitalize="none"
		spellcheck="false"
		aria-invalid={error ? 'true' : undefined}
		aria-describedby={error ? `${id}-error` : undefined}
		bind:value
		{...rest}
	/>
	{#if type === 'password'}
		<button
			type="button"
			class="ct-focus"
			aria-label={shown ? at.hidePassword(label) : at.showPassword(label)}
			title={shown ? at.hide : at.show}
			aria-controls={id}
			onclick={() => (shown = !shown)}
		>
			{#if shown}<EyeOff class="size-5" aria-hidden="true" />{:else}<Eye class="size-5" aria-hidden="true" />{/if}
		</button>
	{/if}
	{#if error}<p id="{id}-error" class="ct-entrance-field-error">{error}</p>{/if}
</div>
