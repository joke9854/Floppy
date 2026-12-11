<script lang="ts" module>
	export type FilterPane = { key: string; label: string; value: string; options: { value: string; label: string }[] };
</script>

<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Funnel from '@lucide/svelte/icons/funnel';
	import { DropdownMenu } from 'bits-ui';
	import { t } from '#lib/strings.ts';

	/**
	 * The Collection's filter menu, as the Library's (FilterMenu.svelte) and
	 * the Django page's Filters menu: a root list (All, then each filter with
	 * its value), each filter opening its pane. A pick applies and closes; the
	 * URL holds the state, so `onpick` and `onclear` only change it.
	 */
	let {
		panes,
		onpick,
		onclear
	}: {
		panes: FilterPane[];
		onpick: (key: string, value: string) => void;
		onclear: () => void;
	} = $props();

	let open = $state(false);
	let paneKey = $state<string | null>(null);
	const pane = $derived(panes.find((entry) => entry.key === paneKey) ?? null);
	const active = $derived(panes.some((entry) => entry.value !== 'all'));

	const valueLabel = (entry: FilterPane) =>
		entry.value === 'all'
			? t.any
			: (entry.options.find((option) => option.value === entry.value)?.label ?? entry.value);

	/** A row that switches panes keeps the menu open. */
	function show(event: Event, key: string | null) {
		event.preventDefault();
		paneKey = key;
	}
</script>

<DropdownMenu.Root bind:open onOpenChange={(next) => next && (paneKey = null)}>
	<DropdownMenu.Trigger class="ct-toolbar-button" aria-label={t.filter} data-active={active}>
		<Funnel class="size-4" aria-hidden="true" />
		<span class="ct-toolbar-label">{t.filter}</span>
	</DropdownMenu.Trigger>
	<DropdownMenu.Portal>
		<DropdownMenu.Content
			side="bottom"
			align="start"
			sideOffset={8}
			class="ct-menu ct-filter-menu z-50 max-h-[min(72dvh,560px)] w-[300px] max-w-[calc(100vw-24px)] overflow-y-auto p-1.5 outline-none"
		>
			{#if !pane}
				<DropdownMenu.Item class="ct-filter-row" onSelect={onclear}>
					<span>{t.all}</span>
					{#if !active}<span class="ct-filter-value">{t.active}</span>{/if}
				</DropdownMenu.Item>
				{#each panes as entry (entry.key)}
					<DropdownMenu.Item class="ct-filter-row" onSelect={(event) => show(event, entry.key)}>
						<span>{entry.label}</span>
						<span class="ct-filter-value">{valueLabel(entry)}</span>
						<ChevronRight class="size-3.5 flex-none text-muted" aria-hidden="true" />
					</DropdownMenu.Item>
				{/each}
			{:else}
				<div class="ct-filter-head">
					<DropdownMenu.Item class="ct-filter-back" aria-label={t.back} onSelect={(event) => show(event, null)}>
						<ChevronLeft class="size-4" aria-hidden="true" />
					</DropdownMenu.Item>
					<span class="ct-filter-title">{pane.label}</span>
				</div>
				{#each pane.options as option (option.value)}
					<DropdownMenu.Item
						class="ct-filter-row"
						aria-pressed={pane.value === option.value}
						onSelect={() => onpick(pane.key, option.value)}
					>
						<span>{option.value === 'all' ? t.any : option.label}</span>
						{#if pane.value === option.value}<Check class="size-4 text-accent" aria-hidden="true" />{/if}
					</DropdownMenu.Item>
				{/each}
			{/if}
		</DropdownMenu.Content>
	</DropdownMenu.Portal>
</DropdownMenu.Root>
