<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import ChevronDown from '@lucide/svelte/icons/chevron-down';
	import './pick-menu.css';

	/**
	 * A labelled dropdown (History's filters, the Statistics preferences): a
	 * field that opens its options below it, inline so a scrolling dialog does
	 * not clip them, with a check on the picked ones. `multiple` keeps it open
	 * and toggles; otherwise a pick closes it. `search` adds a filter box. No
	 * pick shows `placeholder`, which is also a "none" option unless
	 * `required` (one value must stay picked).
	 */
	let {
		label,
		options,
		values = $bindable([]),
		placeholder,
		multiple = false,
		search = '',
		disabled = false,
		required = false,
		noMatches = 'No matches'
	}: {
		label: string;
		options: { value: string; label: string }[];
		values?: string[];
		placeholder: string;
		multiple?: boolean;
		search?: string;
		disabled?: boolean;
		required?: boolean;
		noMatches?: string;
	} = $props();

	let open = $state(false);
	let query = $state('');
	const id = $props.id();

	const shown = $derived.by(() => {
		const needle = query.trim().toLowerCase();
		return needle ? options.filter((option) => option.label.toLowerCase().includes(needle)) : options;
	});
	const summary = $derived.by(() => {
		const names = options.filter((option) => values.includes(option.value)).map((option) => option.label);
		if (!names.length) return placeholder;
		return names.length === 1 ? names[0] : `${names[0]} +${names.length - 1}`;
	});

	function pick(value: string) {
		if (multiple) {
			values = values.includes(value) ? values.filter((other) => other !== value) : [...values, value];
			return;
		}
		values = value ? [value] : [];
		open = false;
	}
</script>

<div class="ct-pick-field">
	<span id="{id}-label">{label}</span>
	<button
		type="button"
		class="ct-pick"
		aria-expanded={open}
		aria-controls="{id}-panel"
		aria-labelledby="{id}-label {id}-value"
		{disabled}
		onclick={() => {
			open = !open;
			query = '';
		}}
	>
		<span id="{id}-value" class:is-placeholder={!values.length}>{summary}</span>
		<ChevronDown class="size-4" aria-hidden="true" />
	</button>
	{#if open}
		<div class="ct-pick__panel" id="{id}-panel">
			{#if search}
				<input class="ct-pick__search" type="search" placeholder={search} aria-label={search} bind:value={query} />
			{/if}
			<div class="ct-pick__options" role="listbox" aria-multiselectable={multiple} aria-labelledby="{id}-label">
				{#if !multiple && !required && !query}
					<button type="button" role="option" aria-selected={!values.length} onclick={() => pick('')}>
						{placeholder}{#if !values.length}<Check class="size-4" aria-hidden="true" />{/if}
					</button>
				{/if}
				{#each shown as option (option.value)}
					{@const on = values.includes(option.value)}
					<button type="button" role="option" aria-selected={on} onclick={() => pick(option.value)}>
						{option.label}{#if on}<Check class="size-4" aria-hidden="true" />{/if}
					</button>
				{:else}
					<p class="ct-pick__none">{noMatches}</p>
				{/each}
			</div>
		</div>
	{/if}
</div>
