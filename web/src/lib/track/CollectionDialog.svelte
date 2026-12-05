<script lang="ts">
	import X from '@lucide/svelte/icons/x';
	import { Dialog } from 'bits-ui';
	import { onMount } from 'svelte';
	import type { components } from '#lib/api/client.ts';
	import { t } from '#lib/strings.ts';
	import CollectionTab from './CollectionTab.svelte';
	import { settlePending, type TrackTarget } from './open.svelte.ts';
	import { tt } from './strings.ts';
	import './track.css';

	type Collection = components['schemas']['TrackCollection'];

	/**
	 * A title's collection dialog (the page's collection_modal.html): its owned
	 * copies and Add Copy. Single episodes have the same form as the track
	 * dialog's Collection tab.
	 */
	let { target, onclose, onsaved }: { target: TrackTarget; onclose: () => void; onsaved: (message: string) => void } =
		$props();

	let collection = $state.raw<Collection | null>(null);
	let problem = $state('');
	onMount(settlePending);

	$effect(() => {
		const path = [target.mediaType, target.source, target.mediaId].map(encodeURIComponent).join('/');
		let live = true;
		fetch(`/api/v1/collection-form/${path}/`, { credentials: 'same-origin' })
			.then(async (response) => {
				if (!response.ok) throw new Error(String(response.status));
				const body = (await response.json()) as Collection;
				if (live) collection = body;
			})
			.catch((error: Error) => {
				if (live) problem = error.message === '503' ? tt.trackProviderDown : tt.trackLoadFailed;
			});
		return () => {
			live = false;
		};
	});
</script>

<Dialog.Root open onOpenChange={(open) => !open && onclose()}>
	<Dialog.Portal>
		<Dialog.Overlay class="fixed inset-0 z-50 bg-black/70" />
		<Dialog.Content class="ct-track is-narrow outline-none" aria-describedby={undefined}>
			<header class="ct-track__head">
				<div class="min-w-0">
					<Dialog.Title class="ct-track__title">{tt.collection}</Dialog.Title>
					{#if collection?.item_title}<p class="ct-track__subtitle">{collection.item_title}</p>{/if}
				</div>
				<Dialog.Close class="ct-track-icon" aria-label={t.close}>
					<X class="size-5" aria-hidden="true" />
				</Dialog.Close>
			</header>
			{#if problem}
				<p class="ct-track__problem" role="alert">{problem}</p>
			{:else if collection}
				<CollectionTab {collection} {onsaved} />
			{:else}
				<div class="ct-track__loading" aria-busy="true">{tt.loading}</div>
			{/if}
		</Dialog.Content>
	</Dialog.Portal>
</Dialog.Root>
