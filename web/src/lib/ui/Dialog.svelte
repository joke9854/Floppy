<script lang="ts">
	import { Dialog } from 'bits-ui';
	import X from '@lucide/svelte/icons/x';
	import type { Snippet } from 'svelte';

	/**
	 * A centred dialog (bits-ui: focus trap, Escape, scroll lock). `sheet`
	 * makes it a bottom sheet on phones, as CineTrack's sheets. `closeLabel`
	 * adds the × button and the larger heading of Django's modals. `wide`:
	 * 720px from md up (the season info modal), `medium` 600px (the Lists
	 * page's forms); `hideTitle` keeps the title
	 * for screen readers when the content shows its own heading.
	 */
	let {
		open = $bindable(false),
		title,
		description = '',
		sheet = false,
		closeLabel = '',
		wide = false,
		medium = false,
		hideTitle = false,
		children
	}: {
		open?: boolean;
		title: string;
		description?: string;
		sheet?: boolean;
		closeLabel?: string;
		wide?: boolean;
		medium?: boolean;
		hideTitle?: boolean;
		children: Snippet;
	} = $props();
</script>

<Dialog.Root bind:open>
	<Dialog.Portal>
		<Dialog.Overlay class="fixed inset-0 z-50 bg-black/55" />
		<Dialog.Content
			class="ct-glass fixed z-50 flex max-h-[85dvh] flex-col gap-4 overflow-y-auto p-6 outline-none {sheet
				? 'inset-x-3 bottom-[calc(10px+env(safe-area-inset-bottom))] rounded-ct-lg md:inset-x-auto md:bottom-auto md:left-1/2 md:top-1/2 md:w-[420px] md:-translate-x-1/2 md:-translate-y-1/2'
				: 'left-1/2 top-1/2 w-[min(92vw,440px)] -translate-x-1/2 -translate-y-1/2 rounded-ct-lg'} {wide
				? 'md:w-[min(92vw,720px)] md:p-7'
				: medium
					? 'md:w-[min(92vw,600px)]'
					: ''}"
		>
			{#if closeLabel}
				<div
					class={hideTitle ? 'absolute top-3.5 right-3.5 z-10' : '-mt-1 -mr-2 flex items-center justify-between gap-3'}
				>
					<Dialog.Title class={hideTitle ? 'sr-only' : 'text-xl font-bold text-text'}>{title}</Dialog.Title>
					<Dialog.Close
						class="ct-focus flex size-9 shrink-0 items-center justify-center rounded-full text-muted transition-colors hover:bg-white/8 hover:text-text"
						aria-label={closeLabel}
					>
						<X class="size-5" aria-hidden="true" />
					</Dialog.Close>
				</div>
			{:else}
				<Dialog.Title class="text-lg font-bold text-text">{title}</Dialog.Title>
			{/if}
			{#if description}
				<Dialog.Description class="text-sm text-muted">{description}</Dialog.Description>
			{/if}
			{@render children()}
		</Dialog.Content>
	</Dialog.Portal>
</Dialog.Root>
