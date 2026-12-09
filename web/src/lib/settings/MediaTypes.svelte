<script lang="ts">
	import LayoutGrid from '@lucide/svelte/icons/layout-grid';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import GripVertical from '@lucide/svelte/icons/grip-vertical';
	import PanelLeft from '@lucide/svelte/icons/panel-left';
	import ImageIcon from '@lucide/svelte/icons/image';
	import Save from '@lucide/svelte/icons/save';
	import { MEDIA_ICONS } from '#lib/shell/nav.ts';
	import { invalidateAll } from '$app/navigation';
	import { djangoForm } from '#lib/csrf.ts';
	import { st } from './strings.ts';
	import { mediaTypesForm, moveEntry, readAnswer, type SettingsMediaType, type SettingsScreen } from './types.ts';

	/**
	 * Media types (sidebar.html): the touch overlay setting, and which types
	 * show and in what order. The page posts every type; saving refreshes the
	 * shell, whose Library follows these types.
	 */
	let { screen }: { screen: SettingsScreen } = $props();
	const sidebar = $derived(screen.sidebar!);

	// svelte-ignore state_referenced_locally
	let types = $state<SettingsMediaType[]>(screen.sidebar!.media_types.map((type) => ({ ...type })));
	// svelte-ignore state_referenced_locally
	let clickable = $state(screen.sidebar!.clickable_media_cards);
	// Dragging a tile moves it as it passes over the others (sidebar.html's
	// sortable cards); the arrows do the same from the keyboard and on touch.
	let dragging = $state<number | null>(null);

	function dragOver(event: DragEvent, index: number) {
		if (dragging === null) return;
		event.preventDefault();
		if (index === dragging) return;
		const next = [...types];
		const [moved] = next.splice(dragging, 1);
		next.splice(index, 0, moved);
		types = next;
		dragging = index;
	}

	let status = $state('');
	let failed = $state(false);
	let busy = $state(false);

	async function save(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		status = '';
		try {
			const answer = await readAnswer(
				await djangoForm(sidebar.save_url, mediaTypesForm(types, clickable), { json: true })
			);
			failed = !answer.saved;
			status = answer.saved
				? answer.changed === false
					? st.noChanges
					: st.mediaTypesSaved
				: (answer.message ?? st.failed);
			if (answer.saved) await invalidateAll();
		} catch {
			failed = true;
			status = st.failed;
		} finally {
			busy = false;
		}
	}
</script>

<form class="ct-settings-rows" onsubmit={save}>
	<section class="ct-settings-section">
		<div>
			<h2><PanelLeft class="ct-settings-icon" aria-hidden="true" />{st.sidebar}</h2>
			<p class="ct-settings-note">{st.mediaTypesNote}</p>
		</div>
		<div class="ct-settings-toggles">
			<label class="ct-settings-toggle">
				<ImageIcon class="size-4" aria-hidden="true" />
				<span>{st.hideOverlay}<small>{st.hideOverlayNote}</small></span>
				<input type="checkbox" role="switch" class="ct-switch" bind:checked={clickable} />
			</label>
		</div>
	</section>
	<section class="ct-settings-section">
		<div>
			<h2><LayoutGrid class="ct-settings-icon" aria-hidden="true" />{st.mediaTypes}</h2>
			<p class="ct-settings-note">{st.mediaTypesHelp}</p>
		</div>
		<ul class="ct-settings-tiles">
			{#each types as type, index (type.value)}
				{@const Icon = MEDIA_ICONS[type.value]}
				<li
					class={['ct-settings-tile', !type.enabled && 'is-off', dragging === index && 'is-dragging']}
					draggable="true"
					ondragstart={(event) => {
						dragging = index;
						event.dataTransfer?.setData('text/plain', type.value);
						if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move';
					}}
					ondragover={(event) => dragOver(event, index)}
					ondrop={(event) => event.preventDefault()}
					ondragend={() => (dragging = null)}
				>
					<span class="ct-settings-tile__grip" title={st.dragToReorder}>
						<GripVertical class="size-4" aria-hidden="true" />
					</span>
					<label class="ct-settings-tile__label">
						{#if Icon}<Icon class="size-4" aria-hidden="true" />{/if}
						<span>{type.label}</span>
						<input type="checkbox" role="switch" class="ct-switch" bind:checked={type.enabled} />
					</label>
					<span class="ct-settings-tile__move">
						<button
							type="button"
							aria-label="{st.moveEarlier}: {type.label}"
							disabled={index === 0}
							onclick={() => (types = moveEntry(types, index, -1))}
						>
							<ChevronLeft class="size-4" aria-hidden="true" />
						</button>
						<button
							type="button"
							aria-label="{st.moveLater}: {type.label}"
							disabled={index === types.length - 1}
							onclick={() => (types = moveEntry(types, index, 1))}
						>
							<ChevronRight class="size-4" aria-hidden="true" />
						</button>
					</span>
				</li>
			{/each}
		</ul>
	</section>
	<div class="ct-settings-actions">
		{#if status}<span class={['ct-settings-status', failed && 'is-error']} role="status">{status}</span>{/if}
		<button type="submit" class="ct-settings-button is-primary" disabled={busy}>
			<Save class="size-4" aria-hidden="true" />{st.savePreferences}
		</button>
	</div>
</form>
