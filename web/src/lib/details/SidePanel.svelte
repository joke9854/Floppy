<script lang="ts">
	import X from '@lucide/svelte/icons/x';
	import { Dialog } from 'bits-ui';
	import type { Snippet } from 'svelte';
	import { t } from '#lib/strings.ts';

	/**
	 * The detail page's side panel (Trakt's drawers: watch history, where to
	 * watch): on the right from md up, a bottom sheet on phones, with the
	 * title and a close button.
	 */
	let { open = $bindable(false), title, children }: { open?: boolean; title: string; children: Snippet } = $props();
</script>

<Dialog.Root bind:open>
	<Dialog.Portal>
		<Dialog.Overlay class="fixed inset-0 z-50 bg-black/55" />
		<Dialog.Content
			class="ct-glass fixed inset-x-3 bottom-[calc(10px+env(safe-area-inset-bottom))] z-50 flex max-h-[85dvh] flex-col gap-4 overflow-y-auto rounded-ct-lg p-6 outline-none md:inset-y-0 md:right-0 md:left-auto md:max-h-none md:w-[400px] md:rounded-none"
		>
			<div class="-mt-1 -mr-2 flex items-center justify-between gap-3">
				<Dialog.Title class="text-xl font-bold text-text">{title}</Dialog.Title>
				<Dialog.Close
					class="ct-focus flex size-9 shrink-0 items-center justify-center rounded-full text-muted transition-colors hover:bg-white/8 hover:text-text"
					aria-label={t.close}
				>
					<X class="size-5" aria-hidden="true" />
				</Dialog.Close>
			</div>
			{@render children()}
		</Dialog.Content>
	</Dialog.Portal>
</Dialog.Root>
