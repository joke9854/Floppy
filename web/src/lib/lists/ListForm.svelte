<script lang="ts">
	import './lists.css';
	import './list-form.css';
	import '#lib/ui/switch.css';
	import Bell from '@lucide/svelte/icons/bell';
	import Eye from '@lucide/svelte/icons/eye';
	import Globe from '@lucide/svelte/icons/globe';
	import LinkIcon from '@lucide/svelte/icons/link';
	import SlidersHorizontal from '@lucide/svelte/icons/sliders-horizontal';
	import X from '@lucide/svelte/icons/x';
	import type { Component } from 'svelte';
	import { detailHref } from '#lib/shell/nav.ts';
	import { djangoForm } from '#lib/csrf.ts';
	import Dialog from '#lib/ui/Dialog.svelte';
	import { lf, ls } from './strings.ts';
	import { addTag, previewUrl, type ListsScreen } from './types.ts';

	/**
	 * Create or edit a list (the page's list_form.html). An edit loads every
	 * field (list_edit_form, JSON) and posts every field back: the form saves
	 * them all, so a field left out would be cleared. Collaborators go by
	 * username. Errors come back per field, which the page drops on edit.
	 */
	let {
		open = $bindable(false),
		listId = null,
		smart = false,
		screen,
		onsaved
	}: {
		open?: boolean;
		listId?: number | null;
		smart?: boolean;
		screen: ListsScreen;
		onsaved: (location: string | null) => void;
	} = $props();

	interface Values {
		list_id: number | null;
		name: string;
		description: string;
		tags: string[];
		collaborators: string[];
		allow_recommendations: boolean;
		is_smart: boolean;
		is_public: boolean;
		include_notes: boolean;
		public_slug: string;
		can_delete: boolean;
		activity_url: string;
	}

	const blank = (isSmart: boolean): Values => ({
		list_id: null,
		name: '',
		description: '',
		tags: [],
		collaborators: [],
		allow_recommendations: false,
		is_smart: isSmart,
		is_public: false,
		include_notes: false,
		public_slug: '',
		can_delete: false,
		activity_url: ''
	});

	let values = $state<Values>(blank(false));
	let loaded = $state(false);
	let saving = $state(false);
	let errors = $state<Record<string, string[]>>({});
	let tagDraft = $state('');
	let userDraft = $state('');
	// Usernames offered as you type, as the Django form's select2 picker (P4-O4).
	let userOptions = $state<string[]>([]);
	let userTimer: ReturnType<typeof setTimeout> | undefined;

	/** A picked suggestion (no inputType, or a replacement) adds the user at once. */
	function typedUser(event: Event & { currentTarget: HTMLInputElement }) {
		const value = event.currentTarget.value;
		const kind = event instanceof InputEvent ? event.inputType : '';
		if ((!kind || kind === 'insertReplacementText') && userOptions.includes(value)) {
			values.collaborators = addTag(values.collaborators, value);
			userDraft = '';
			userOptions = [];
			return;
		}
		searchUsers(value);
	}

	function searchUsers(value: string) {
		clearTimeout(userTimer);
		const query = value.trim();
		if (!query) {
			userOptions = [];
			return;
		}
		userTimer = setTimeout(async () => {
			try {
				const response = await fetch(`/api/v1/lists/collaborators/search/?${new URLSearchParams({ q: query })}`, {
					credentials: 'same-origin',
					headers: { accept: 'application/json' }
				});
				if (!response.ok || userDraft.trim() !== query) return;
				const { results } = (await response.json()) as { results: string[] };
				userOptions = results.filter((name) => !values.collaborators.includes(name));
			} catch {
				// Offline: typing a username still works.
			}
		}, 200);
	}
	let confirming = $state(false);

	$effect(() => {
		if (!open) return;
		errors = {};
		confirming = false;
		tagDraft = '';
		userDraft = '';
		if (listId === null) {
			values = blank(smart);
			loaded = true;
			return;
		}
		loaded = false;
		const url = screen.urls.edit_form.replace('{id}', String(listId));
		fetch(url, { credentials: 'same-origin', headers: { accept: 'application/json' } })
			.then((response) => (response.ok ? response.json() : Promise.reject(response.status)))
			.then((body) => {
				values = { ...body, collaborators: body.collaborators.map((entry: { username: string }) => entry.username) };
				loaded = true;
			})
			.catch(() => (errors = { __all__: [ls.failed] }));
	});

	function fields(): Record<string, string | string[]> {
		const data: Record<string, string | string[]> = {
			name: values.name,
			description: values.description,
			tags: values.tags,
			collaborator_usernames: values.collaborators,
			// Posted even while hidden, as the page's form does, so it is kept.
			public_slug: values.public_slug
		};
		if (values.list_id !== null) data.list_id = String(values.list_id);
		for (const flag of ['allow_recommendations', 'is_smart', 'is_public', 'include_notes'] as const) {
			if (values[flag]) data[flag] = 'on';
		}
		if (values.list_id === null && values.is_smart) data.smart_create_flow = '1';
		return data;
	}

	async function save() {
		saving = true;
		errors = {};
		try {
			const response = await djangoForm(values.list_id === null ? screen.urls.create : screen.urls.edit, fields(), {
				json: true
			});
			const body = await response.json().catch(() => ({}));
			if (!response.ok || !body.saved) {
				errors = body.errors ?? { __all__: [body.error ?? ls.failed] };
			} else {
				open = false;
				// A new smart list opens its rules, as the page does.
				onsaved(values.list_id === null && values.is_smart ? body.location : null);
			}
		} catch {
			errors = { __all__: [ls.failed] };
		}
		saving = false;
	}

	async function remove() {
		if (values.list_id === null) return;
		saving = true;
		try {
			const response = await djangoForm(screen.urls.delete, { list_id: String(values.list_id) }, { json: true });
			const body = await response.json().catch(() => ({}));
			if (!response.ok || !body.deleted) throw new Error(body.error ?? ls.failed);
			open = false;
			onsaved(null);
		} catch (error) {
			errors = { __all__: [error instanceof Error ? error.message : ls.failed] };
		}
		saving = false;
		confirming = false;
	}

	function keyAdd(event: KeyboardEvent, kind: 'tag' | 'user') {
		if (event.key !== 'Enter' && event.key !== ',') return;
		event.preventDefault();
		if (kind === 'tag') {
			values.tags = addTag(values.tags, tagDraft);
			tagDraft = '';
		} else {
			values.collaborators = addTag(values.collaborators, userDraft);
			userDraft = '';
		}
	}

	const reference = $derived(values.list_id === null ? '' : String(values.list_id));
	// The share URL's fixed part, shown before the slug as on the Django form.
	const urlPrefix = $derived(screen.urls.url_template.split('__ref__')[0]);
	const currentUrl = $derived(reference ? previewUrl(screen.urls.url_template, values.public_slug, reference) : '');

	/** The web's address for a share URL (the list's page under the web's base). */
	function pageHref(url: string): string {
		try {
			return detailHref(new URL(url, window.location.origin).pathname);
		} catch {
			return url;
		}
	}

	type Flag = 'allow_recommendations' | 'is_smart' | 'is_public' | 'include_notes';
	const tagOptions = $derived(screen.tag_options.filter((tag) => !values.tags.includes(tag)));
</script>

<Dialog bind:open title={listId === null ? lf.createTitle : lf.editTitle} closeLabel={lf.close} sheet medium>
	{#if loaded}
		<form
			class="ct-list-form"
			onsubmit={(event) => {
				event.preventDefault();
				save();
			}}
		>
			{#if errors.__all__}<p class="ct-list-form__error" role="alert">{errors.__all__.join(' ')}</p>{/if}
			<label>
				<span>{lf.name}</span>
				<input bind:value={values.name} required maxlength="255" />
				{#if errors.name}<small class="ct-list-form__error">{errors.name.join(' ')}</small>{/if}
			</label>
			<label>
				<span>{lf.description}</span>
				<textarea bind:value={values.description} rows="4"></textarea>
			</label>
			<div class="ct-list-form__pair">
				<div class="ct-list-form__field">
					<span>{lf.tags}</span>
					<div class="ct-chips">
						{#each values.tags as tag (tag)}
							<span class="ct-chip">
								{tag}
								<button
									type="button"
									aria-label={lf.remove(tag)}
									onclick={() => (values.tags = values.tags.filter((t) => t !== tag))}
								>
									<X class="size-3" aria-hidden="true" />
								</button>
							</span>
						{/each}
						<input
							bind:value={tagDraft}
							list="ct-list-tag-options"
							placeholder={lf.tagsPlaceholder}
							onkeydown={(event) => keyAdd(event, 'tag')}
							onblur={() => {
								values.tags = addTag(values.tags, tagDraft);
								tagDraft = '';
							}}
						/>
						<datalist id="ct-list-tag-options">
							{#each tagOptions as tag (tag)}<option value={tag}></option>{/each}
						</datalist>
					</div>
					<small>{lf.tagsHelp}</small>
				</div>
				<div class="ct-list-form__field">
					<span>{lf.collaborators}</span>
					<div class="ct-chips">
						{#each values.collaborators as name (name)}
							<span class="ct-chip">
								{name}
								<button
									type="button"
									aria-label={lf.remove(name)}
									onclick={() => (values.collaborators = values.collaborators.filter((n) => n !== name))}
								>
									<X class="size-3" aria-hidden="true" />
								</button>
							</span>
						{/each}
						<input
							bind:value={userDraft}
							placeholder={lf.collaboratorsPlaceholder}
							autocomplete="off"
							list="ct-list-user-options"
							oninput={(event) => typedUser(event)}
							onkeydown={(event) => keyAdd(event, 'user')}
							onblur={() => {
								values.collaborators = addTag(values.collaborators, userDraft);
								userDraft = '';
							}}
						/>
						<datalist id="ct-list-user-options">
							{#each userOptions as name (name)}<option value={name}></option>{/each}
						</datalist>
					</div>
					{#if errors.collaborators}
						<small class="ct-list-form__error">{errors.collaborators.join(' ')}</small>
					{:else}
						<small>{lf.collaboratorsHelp}</small>
					{/if}
				</div>
			</div>
			<div class="ct-list-form__toggles">
				{@render toggle(Bell, 'allow_recommendations', lf.recommendations, lf.recommendationsHelp, !values.is_public)}
				{@render toggle(SlidersHorizontal, 'is_smart', lf.smart, lf.smartHelp, false)}
				{@render toggle(Globe, 'is_public', lf.public, lf.publicHelp, false)}
				{@render toggle(Eye, 'include_notes', lf.notes, lf.notesHelp, !values.is_public)}
			</div>
			<div class="ct-list-form__url">
				<div class="ct-list-form__url-head">
					<span><LinkIcon class="size-4" aria-hidden="true" />{lf.slug}</span>
					{#if currentUrl}
						<small>{lf.currentUrl} <a href={pageHref(currentUrl)}>{currentUrl}</a></small>
					{:else}
						<small>{lf.saveToGenerate}</small>
					{/if}
				</div>
				{#if values.is_public}
					<label class="ct-list-form__slug">
						<span>{urlPrefix}</span>
						<input bind:value={values.public_slug} maxlength="255" aria-label={lf.slug} />
					</label>
					{#if errors.public_slug}
						<small class="ct-list-form__error">{errors.public_slug.join(' ')}</small>
					{:else}
						<small>{lf.slugHelp}</small>
					{/if}
				{:else}
					<small>{lf.slugPrivate}</small>
				{/if}
			</div>

			{#if confirming}
				<div class="ct-list-form__confirm is-footer" role="alertdialog">
					<p>{lf.confirmDelete(values.name)}</p>
					<div class="ct-list-form__actions">
						<button type="button" class="ct-lists-button" onclick={() => (confirming = false)}>{lf.cancel}</button>
						<button type="button" class="ct-lists-button is-danger" disabled={saving} onclick={remove}>
							{lf.confirmDeleteButton}
						</button>
					</div>
				</div>
			{:else}
				<div class="ct-list-form__actions is-footer">
					{#if values.list_id !== null}
						{#if values.activity_url}
							<a class="ct-lists-button ct-list-form__activity" href={values.activity_url} data-sveltekit-reload>
								{lf.activity}
							</a>
						{/if}
						<button
							type="button"
							class="ct-lists-button is-danger"
							disabled={!values.can_delete || saving}
							onclick={() => (confirming = true)}
						>
							{lf.delete}
						</button>
					{/if}
					<button type="submit" class="ct-lists-button is-primary" disabled={saving}>
						{saving ? lf.saving : values.list_id === null ? lf.create : lf.save}
					</button>
				</div>
			{/if}
		</form>
	{:else if errors.__all__}
		<p class="ct-list-form__error" role="alert">{errors.__all__.join(' ')}</p>
	{:else}
		<p class="ct-list-form__note">{lf.loading}</p>
	{/if}
</Dialog>

<!-- A setting as the Django form's switch cards: icon, name and help, and the switch. -->
{#snippet toggle(Icon: Component<{ class?: string }>, key: Flag, title: string, help: string, disabled: boolean)}
	<label class={['ct-list-form__toggle', disabled && 'is-disabled']}>
		<Icon class="ct-list-form__toggle-icon" />
		<span class="ct-list-form__toggle-text">{title}<small>{help}</small></span>
		<input type="checkbox" role="switch" class="ct-switch" bind:checked={values[key]} {disabled} />
	</label>
{/snippet}
