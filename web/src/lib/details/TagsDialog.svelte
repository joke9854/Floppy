<script lang="ts">
	import '#lib/discover/lists-dialog.css';
	import { djangoForm } from '#lib/csrf.ts';
	import Dialog from '#lib/ui/LazyDialog.svelte';
	import { t } from '#lib/strings.ts';
	import { dt } from './strings.ts';

	/**
	 * A title's Manage tags dialog (the page's tags_modal, fill_tags.html):
	 * the user's tags with Add or Remove for this title, and a new tag.
	 * Opening it creates the title's Item when it has none, as the page does.
	 */
	let { url = $bindable(null) }: { url?: string | null } = $props();

	interface TagsPayload {
		item_id: number;
		title: string;
		tags: { id: number; name: string; has_item: boolean }[];
	}

	let payload = $state<TagsPayload | null>(null);
	let failed = $state('');
	let busy = $state<number | 'new' | null>(null);
	let name = $state('');
	let open = $derived(url !== null);

	async function load(source: string) {
		failed = '';
		try {
			const response = await fetch(source, { credentials: 'same-origin', headers: { accept: 'application/json' } });
			if (!response.ok) throw new Error(String(response.status));
			const next: TagsPayload = await response.json();
			if (url === source) payload = next;
		} catch {
			if (url === source) failed = dt.tagsFailed;
		}
	}

	$effect(() => {
		if (url) {
			payload = null;
			name = '';
			load(url);
		}
	});

	async function toggle(tagId: number) {
		if (!payload || busy !== null) return;
		busy = tagId;
		failed = '';
		try {
			const response = await djangoForm('/tag_item_toggle', {
				item_id: String(payload.item_id),
				tag_id: String(tagId)
			});
			if (!response.ok) throw new Error(String(response.status));
			const tag = payload.tags.find((entry) => entry.id === tagId);
			if (tag) tag.has_item = !tag.has_item;
		} catch {
			failed = dt.actionFailed;
		}
		busy = null;
	}

	async function create(event: SubmitEvent) {
		event.preventDefault();
		const text = name.trim();
		if (!payload || !text || busy !== null || !url) return;
		busy = 'new';
		failed = '';
		try {
			const response = await djangoForm('/tag_create', { name: text, item_id: String(payload.item_id) });
			if (!response.ok) throw new Error(String(response.status));
			name = '';
			await load(url);
		} catch {
			failed = dt.actionFailed;
		}
		busy = null;
	}
</script>

<Dialog
	bind:open={
		() => open,
		(value) => {
			if (!value) url = null;
		}
	}
	title={dt.tags}
	closeLabel={t.close}
	sheet
>
	{#if payload}
		<ul class="ct-lists-rows">
			{#each payload.tags as tag (tag.id)}
				<li class="ct-lists-row">
					<span>{tag.name}</span>
					<button
						type="button"
						class={['ct-lists-toggle', tag.has_item && 'is-on']}
						disabled={busy === tag.id}
						aria-pressed={tag.has_item}
						aria-label="{tag.has_item ? dt.removeTag : dt.addTag}: {tag.name}"
						onclick={() => toggle(tag.id)}
					>
						{tag.has_item ? dt.removeTag : dt.addTag}
					</button>
				</li>
			{:else}
				<li class="ct-lists-dialog-empty">{dt.noTags}</li>
			{/each}
		</ul>
		<form class="ct-tags-new" onsubmit={create}>
			<label class="sr-only" for="ct-tags-new">{dt.newTag}</label>
			<input id="ct-tags-new" type="text" maxlength="100" placeholder={dt.newTag} bind:value={name} />
			<button type="submit" class="ct-lists-toggle" disabled={!name.trim() || busy !== null}>{dt.addTag}</button>
		</form>
	{:else if !failed}
		<p class="ct-lists-dialog-empty" aria-live="polite">{dt.loadingTags}</p>
	{/if}
	{#if failed}<p class="ct-lists-error" role="alert">{failed}</p>{/if}
</Dialog>
