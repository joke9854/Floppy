<script lang="ts">
	import { invalidate } from '$app/navigation';
	import { djangoForm } from '#lib/csrf.ts';
	import PreferenceField from './PreferenceField.svelte';
	import { st } from './strings.ts';
	import { readAnswer, type SettingsScreen } from './types.ts';

	/**
	 * Appearance (appearance.html): the desktop sidebar style and, when
	 * floating, how it shows its labels, then how cards look. The page's detail-layout editor is
	 * hidden there too; its saved layouts post back unchanged.
	 */
	let { screen }: { screen: SettingsScreen } = $props();
	const appearance = $derived(screen.appearance!);

	// svelte-ignore state_referenced_locally
	let style = $state(screen.appearance!.sidebar_style);
	// svelte-ignore state_referenced_locally
	let floating = $state(screen.appearance!.floating_sidebar);
	// svelte-ignore state_referenced_locally
	let cards = $state<Record<string, string>>({ ...screen.appearance!.card_values });
	let status = $state('');
	let failed = $state(false);
	let busy = $state(false);

	const floatingHint = $derived(appearance.floating_choices.find((choice) => choice.value === floating)?.hint ?? '');

	async function save(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		status = '';
		try {
			const answer = await readAnswer(
				await djangoForm(
					appearance.save_url,
					{
						sidebar_style: style,
						floating_sidebar: floating,
						...cards,
						detail_layouts: JSON.stringify(appearance.detail_layouts)
					},
					{ json: true }
				)
			);
			failed = !answer.saved;
			status = answer.saved ? st.appearanceSaved : (answer.message ?? st.failed);
			if (answer.saved) await invalidate('floppy:settings');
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
			<h2>{st.sidebar}</h2>
			<p class="ct-settings-note">{st.sidebarNote}</p>
		</div>
		<div class="ct-settings-options" role="radiogroup" aria-label={st.sidebar}>
			{#each appearance.sidebar_styles as option (option.value)}
				<label class="ct-settings-option is-preview">
					<!-- The Django cards' sketch of the layout: the sidebar, then poster tiles. -->
					<span class={['ct-appearance-preview', option.value === 'floating' && 'is-floating']} aria-hidden="true">
						<span class="ct-appearance-preview__bar">
							{#each { length: 7 }, index (index)}<i></i>{/each}
						</span>
						<span class="ct-appearance-preview__page">
							<i class="is-title"></i>
							{#each ['#c96a2e', '#4d9a53', '#a43c44', '#a8892f', '#8f3e7f', '#465a73', '#a8462b', '#2f7b60'] as color (color)}
								<i style:background-color={color}></i>
							{/each}
						</span>
					</span>
					<span class="ct-settings-check">
						<input type="radio" name="sidebar_style" value={option.value} bind:group={style} />
						<span>{option.label}<small>{option.hint}</small></span>
					</span>
				</label>
			{/each}
		</div>
		{#if style === 'floating'}
			<fieldset class="ct-settings-rows">
				<legend class="ct-settings-field">{st.floating}</legend>
				<div class="ct-settings-segments">
					{#each appearance.floating_choices as option (option.value)}
						<label>
							<input type="radio" name="floating_sidebar" value={option.value} bind:group={floating} />{option.label}
						</label>
					{/each}
				</div>
				<p class="ct-settings-note">{floatingHint}</p>
			</fieldset>
		{/if}
	</section>
	<section class="ct-settings-section">
		<div>
			<h2>{st.cards}</h2>
			<p class="ct-settings-note">{st.cardsNote}</p>
		</div>
		<div class="ct-settings-prefs">
			{#each appearance.card_fields as field (field.name)}
				<PreferenceField {field} bind:value={cards[field.name]!} />
			{/each}
		</div>
	</section>
	<div class="ct-settings-section">
		<div class="ct-settings-actions is-split">
			<div>
				<p class="ct-settings-field">{st.appearance}</p>
				<p class="ct-settings-note">{appearance.is_demo ? st.demo : st.changesAfterSaving}</p>
			</div>
			<div class="ct-settings-actions">
				{#if status}<span class={['ct-settings-status', failed && 'is-error']} role="status">{status}</span>{/if}
				<button type="submit" class="ct-settings-button is-primary" disabled={busy || appearance.is_demo}>
					{st.saveAppearance}
				</button>
			</div>
		</div>
	</div>
</form>
