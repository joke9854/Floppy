<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/settings/settings.css';
	import '#lib/ui/switch.css';
	import Check from '@lucide/svelte/icons/check';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import GripVertical from '@lucide/svelte/icons/grip-vertical';
	import { goto } from '$app/navigation';
	import { djangoForm } from '#lib/csrf.ts';
	import { moveEntry, readAnswer } from '#lib/settings/types.ts';
	import { setupHref } from '#lib/setup/href.ts';
	import { su } from '#lib/setup/strings.ts';
	import { BASE } from '#lib/paths.ts';
	import { detailHref, MEDIA_ICONS } from '#lib/shell/nav.ts';
	import type { PageProps } from './$types';

	/**
	 * First-run setup (users/onboarding/*.html, P4-P6): one step of the Django
	 * wizard at a time. The forms post to the step views, which answer JSON
	 * with the next step's path; connecting a service opens Settings > Import.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);

	// Step 1's list (order and switches) and step 2's picks, fresh per step.
	let types = $state.raw<{ value: string; label: string; enabled: boolean }[]>([]);
	let picked = $state<string[]>([]);
	$effect.pre(() => {
		types = (screen.media_types ?? []).map((type) => ({ ...type }));
		picked = [...(screen.services?.selected ?? [])];
	});

	// Dragging a tile moves it as it passes over the others, as in Settings >
	// Media types; the arrows do the same from the keyboard and on touch.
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

	let busy = $state(false);
	let problem = $state('');

	/** Post a step's form; the answer's `location` is where the wizard goes next. */
	async function post(url: string, fields: Record<string, string | string[]> = {}) {
		if (busy) return;
		busy = true;
		problem = '';
		try {
			const response = await djangoForm(url, fields, { json: true });
			const body = (await response
				.clone()
				.json()
				.catch(() => ({}))) as { location?: string };
			const answer = await readAnswer(response);
			if (!answer.saved) {
				problem = answer.message || su.failed;
				return;
			}
			await goto(setupHref(body.location ?? '/setup/'), { invalidateAll: true });
		} catch {
			problem = su.failed;
		} finally {
			busy = false;
		}
	}

	function saveTypes(action?: 'skip') {
		if (action === 'skip') return post(screen.save_url!, { action: 'skip' });
		return post(screen.save_url!, {
			media_types_checkboxes: types.filter((type) => type.enabled).map((type) => type.value),
			sidebar_media_type_order: types.map((type) => type.value).join(',')
		});
	}

	function toggle(slug: string, on: boolean) {
		picked = on ? [...picked, slug] : picked.filter((value) => value !== slug);
	}
</script>

<svelte:head>
	<title>{su.title} · Floppy</title>
</svelte:head>

<div class="ct-screen mx-auto w-full max-w-2xl px-4 py-8">
	{#if screen.steps?.length}
		<div class="mb-8 flex flex-wrap items-center justify-between gap-4">
			<ol class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs font-semibold" aria-label={su.title}>
				{#each screen.steps as step, index (step.slug)}
					<li class="flex items-center gap-2" aria-current={step.state === 'active' ? 'step' : undefined}>
						<span
							class={[
								'flex items-center gap-1.5 rounded-md px-2 py-1 whitespace-nowrap',
								step.state === 'active'
									? 'bg-accent text-accent-contrast'
									: step.state === 'done'
										? 'bg-surface-strong text-text-secondary'
										: 'text-muted'
							]}
						>
							{#if step.state === 'done'}<Check class="size-3.5" aria-hidden="true" />{/if}
							{step.label}
						</span>
						{#if index < screen.steps.length - 1}<span class="text-muted" aria-hidden="true">›</span>{/if}
					</li>
				{/each}
			</ol>
			<a href="{BASE}/" class="ct-focus ml-auto text-xs text-muted underline hover:text-text">{su.finishLater}</a>
		</div>
	{/if}

	{#if screen.step === 'media_types'}
		<h1 class="text-2xl font-bold tracking-tight">{su.mediaTitle}</h1>
		<p class="mt-2 text-sm text-muted">{su.mediaIntro}</p>
		<!-- Settings > Media types' tiles: icon, switch, drag or arrows to reorder. -->
		<ul class="ct-settings-tiles is-setup mt-6">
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
					<span class="ct-settings-tile__grip" title={su.dragToReorder}>
						<GripVertical class="size-4" aria-hidden="true" />
					</span>
					<label class="ct-settings-tile__label">
						{#if Icon}<Icon class="size-4" aria-hidden="true" />{/if}
						<span>{type.label}</span>
						<input
							type="checkbox"
							role="switch"
							class="ct-switch"
							checked={type.enabled}
							onchange={(event) =>
								(types = types.map((entry) =>
									entry.value === type.value ? { ...entry, enabled: event.currentTarget.checked } : entry
								))}
						/>
					</label>
					<span class="ct-settings-tile__move">
						<button
							type="button"
							aria-label="{su.moveUp}: {type.label}"
							disabled={index === 0}
							onclick={() => (types = moveEntry(types, index, -1))}
						>
							<ChevronLeft class="size-4" aria-hidden="true" />
						</button>
						<button
							type="button"
							aria-label="{su.moveDown}: {type.label}"
							disabled={index === types.length - 1}
							onclick={() => (types = moveEntry(types, index, 1))}
						>
							<ChevronRight class="size-4" aria-hidden="true" />
						</button>
					</span>
				</li>
			{/each}
		</ul>
		<p class="mt-4 text-xs text-muted">{su.mediaNote}</p>
		<div class="ct-settings-actions mt-6">
			<button type="button" class="ct-settings-button" disabled={busy} onclick={() => saveTypes('skip')}>
				{su.chooseLater}
			</button>
			<button type="button" class="ct-settings-button is-primary" disabled={busy} onclick={() => saveTypes()}>
				{su.continue}
			</button>
		</div>
	{:else if screen.step === 'services' && screen.services}
		{@const services = screen.services}
		<p class="text-xs font-semibold text-muted">{su.servicesStep(services.step_number, services.step_total)}</p>
		<h1 class="mt-1 text-2xl font-bold tracking-tight">{su.servicesTitle(services.media_type_label)}</h1>
		<p class="mt-2 text-sm text-muted">{su.servicesIntro}</p>
		{#if services.candidates.length}
			<ul class="mt-6 grid gap-3 sm:grid-cols-2">
				{#each services.candidates as source (source.slug)}
					<li>
						<label class="ct-settings-check is-boxed rounded-ct-md bg-white/5">
							<input
								type="checkbox"
								checked={picked.includes(source.slug)}
								onchange={(event) => toggle(source.slug, event.currentTarget.checked)}
							/>
							<span>{source.name}</span>
						</label>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="mt-6 text-sm text-muted">{su.servicesNone(services.media_type_label)}</p>
		{/if}
		<div class="ct-settings-actions mt-6">
			<span class="mr-auto text-xs text-muted">{su.servicesShared}</span>
			<button
				type="button"
				class="ct-settings-button is-primary"
				disabled={busy}
				onclick={() => post(screen.save_url!, { sources: picked })}
			>
				{services.is_last_step ? su.continue : su.next}
			</button>
		</div>
	{:else if screen.step === 'services_summary' && screen.summary}
		{@const summary = screen.summary}
		<h1 class="text-2xl font-bold tracking-tight">{su.summaryTitle(summary.media_type_count)}</h1>
		{#if summary.sources.length}
			<p class="mt-2 text-sm text-muted">{su.summaryIntro}</p>
			<ul class="mt-6 flex flex-wrap gap-2">
				{#each summary.sources as source (source.slug)}
					<li class="rounded-ct-sm bg-white/5 px-3 py-1.5 text-sm">{source.name}</li>
				{/each}
			</ul>
			<p class="mt-4 text-xs text-muted">{su.summaryLaterNote}</p>
		{:else}
			<p class="mt-2 text-sm text-muted">{su.summaryNone}</p>
		{/if}
		<div class="ct-settings-actions mt-6">
			<button
				type="button"
				class="ct-settings-button"
				disabled={busy}
				onclick={() => post(screen.save_url!, { action: 'later' })}
			>
				{su.setUpLater}
			</button>
			<button
				type="button"
				class="ct-settings-button is-primary"
				disabled={busy}
				onclick={() => post(screen.save_url!)}
			>
				{summary.sources.length ? su.setUpNow : su.continue}
			</button>
		</div>
	{:else if screen.step === 'service_setup' && screen.connect}
		{@const connect = screen.connect}
		<h1 class="text-2xl font-bold tracking-tight">{su.connectTitle}</h1>
		<p class="mt-2 text-sm text-muted">{su.remaining(connect.remaining_count)}</p>
		<section class="mt-6 rounded-ct-md bg-white/5 p-5">
			<h2 class="text-lg font-semibold">{su.connectSource(connect.source.name)}</h2>
			{#if su.connectKind[connect.source.setup_kind]}
				<p class="mt-1 text-sm text-muted">{su.connectKind[connect.source.setup_kind]}</p>
			{/if}
			<p class="mt-3 text-sm text-text-secondary">{su.connectIntro}</p>
			<div class="ct-settings-actions mt-5">
				<button type="button" class="ct-settings-button" disabled={busy} onclick={() => post(connect.skip_url)}>
					{su.skipForNow}
				</button>
				<a class="ct-settings-button is-primary" href={detailHref(connect.import_url)}>
					{su.connectSource(connect.source.name)}
				</a>
			</div>
		</section>
		<p class="mt-4 text-xs text-muted">{su.skipNote}</p>
	{:else if screen.step === 'integration_setup' && screen.integration}
		{@const integration = screen.integration}
		<h1 class="text-2xl font-bold tracking-tight">{su.integrationTitle}</h1>
		<p class="mt-2 text-sm text-muted">{su.integrationIntro(integration.source.name)}</p>
		<p class="mt-2 text-sm text-muted">{su.integrationNote}</p>
		<div class="ct-settings-actions mt-6">
			<button type="button" class="ct-settings-button" disabled={busy} onclick={() => post(integration.skip_url)}>
				{su.skipForNow}
			</button>
			<a class="ct-settings-button is-primary" href={detailHref(integration.integrations_url)}>
				{su.integrationOpen(integration.source.name)}
			</a>
		</div>
		<p class="mt-4 text-xs text-muted">{su.integrationSkipNote}</p>
	{:else if screen.step === 'import_status'}
		<h1 class="text-2xl font-bold tracking-tight">{su.importTitle}</h1>
		{#if screen.imports?.length}
			<p class="mt-2 text-sm text-muted">{su.importIntro}</p>
			<ul class="mt-6 grid gap-3 sm:grid-cols-2">
				{#each screen.imports as item (item.slug)}
					<li class="flex items-center gap-3 rounded-ct-md bg-white/5 p-3 text-sm">
						<span>{item.name}</span>
						<span class="ml-auto rounded-ct-sm bg-white/5 px-2 py-1 text-xs font-medium text-text-secondary">
							{su.importState[item.state]}
						</span>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="mt-2 text-sm text-muted">{su.importNone}</p>
		{/if}
		<p class="mt-4 text-xs text-muted">{su.importNote}</p>
		<div class="ct-settings-actions mt-6">
			<button
				type="button"
				class="ct-settings-button is-primary"
				disabled={busy}
				onclick={() => post(screen.save_url!)}
			>
				{su.continue}
			</button>
		</div>
	{/if}
	{#if problem}
		<p role="alert" class="mt-4 text-sm text-error">{problem}</p>
	{/if}
</div>
