<script lang="ts">
	import Check from '@lucide/svelte/icons/check';
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import ListPlus from '@lucide/svelte/icons/list-plus';
	import Plus from '@lucide/svelte/icons/plus';
	import { DropdownMenu } from 'bits-ui';
	import type { components } from '#lib/api/client.ts';
	import { djangoForm } from '#lib/csrf.ts';
	import { t } from '#lib/strings.ts';
	import { notify } from '#lib/track/open.svelte.ts';

	type Actions = components['schemas']['HomeCardActions'];
	type Choice = components['schemas']['HomeStatusChoice'];

	/**
	 * A poster card's quick actions (Home, and the detail page's rows) over the poster's top-right corner,
	 * as Discover's (shown on hover or keyboard focus with a mouse, always on
	 * touch screens): the status menu, the detail page's quick menu (one post
	 * changes only the status), and the custom lists dialog.
	 */
	let {
		actions,
		statuses,
		title,
		onlists,
		onchanged
	}: {
		actions: Actions;
		statuses: Choice[];
		title: string;
		onlists: (url: string) => void;
		/** After a change is saved, with the new status. The menu stays off until it is done. */
		onchanged: (status: string) => unknown;
	} = $props();

	let open = $state(false);
	let busy = $state(false);
	// The status on screen: the picked one until Home's data catches up.
	let picked = $state<{ from: string | null; value: string } | null>(null);
	const status = $derived(picked && picked.from === actions.status ? picked.value : actions.status);
	const current = $derived(statuses.find((choice) => choice.value === status));

	async function setStatus(value: string) {
		if (busy || value === status) return;
		busy = true;
		picked = { from: actions.status, value };
		try {
			const response = await djangoForm(
				actions.status_url,
				{ ...actions.status_fields, status: value, next: location.pathname },
				{ json: true }
			);
			const body = await response.json().catch(() => ({}));
			if (!response.ok || body.saved === false) throw new Error(body.error ?? '');
			notify(body.message ?? '');
			// Saved: a page that could not reload catches up on its next load.
			await Promise.resolve(onchanged(value)).catch(() => {});
		} catch (error) {
			picked = null;
			notify((error instanceof Error && error.message) || t.cardActionFailed);
		} finally {
			busy = false;
		}
	}

	const item =
		'flex h-10 cursor-pointer items-center gap-3 rounded-ct-xs px-3 text-[14px] font-semibold text-text-secondary outline-none data-highlighted:bg-white/8 data-highlighted:text-text';
</script>

<div class={['ct-home-card-actions', open && 'is-open']}>
	<DropdownMenu.Root bind:open>
		<DropdownMenu.Trigger
			class="ct-home-card-action"
			aria-label={current ? t.cardStatusMenu(current.label, title) : `${t.cardAddToTracker}: ${title}`}
			title={current ? current.label : t.cardAddToTracker}
			disabled={busy}
		>
			<!-- A neutral icon: the status chip already shows the status. -->
			{#if current}
				<Ellipsis class="size-4" aria-hidden="true" />
			{:else}
				<Plus class="size-4" aria-hidden="true" />
			{/if}
		</DropdownMenu.Trigger>
		<DropdownMenu.Portal>
			<DropdownMenu.Content
				side="bottom"
				align="end"
				sideOffset={6}
				class="ct-menu z-50 min-w-[200px] p-1.5 outline-none"
			>
				{#each statuses as choice (choice.value)}
					<DropdownMenu.Item class={item} onSelect={() => setStatus(choice.value)}>
						<span class="flex-1">{choice.label}</span>
						{#if choice.value === status}<Check class="size-4 text-accent" aria-hidden="true" />{/if}
					</DropdownMenu.Item>
				{/each}
			</DropdownMenu.Content>
		</DropdownMenu.Portal>
	</DropdownMenu.Root>
	{#if actions.lists_url}
		<button
			type="button"
			class="ct-home-card-action"
			title={t.cardAddToLists}
			aria-label="{t.cardAddToLists}: {title}"
			onclick={() => onlists(actions.lists_url)}
		>
			<ListPlus class="size-4" aria-hidden="true" />
		</button>
	{/if}
</div>
