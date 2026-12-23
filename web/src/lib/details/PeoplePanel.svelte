<script lang="ts">
	import type { components } from '#lib/api/client.ts';
	import { ls } from './lazyStrings.ts';
	import { detailLink } from './link.ts';
	import SidePanel from './SidePanel.svelte';
	import { dt } from './strings.ts';
	import { fadeIn } from '#lib/media/fade.ts';

	type People = components['schemas']['DetailPeople'];
	type Tab = 'characters' | 'cast' | 'crew';

	/**
	 * The full cast and crew (the row's See All): the rows show the first 20,
	 * this reads everyone (GET .../people/) when it opens. Characters and Cast
	 * list the cast as the row's tabs do; Crew is grouped by department.
	 */
	let { open = $bindable(false), path, start }: { open?: boolean; path: string; start: Tab } = $props();

	let people = $state.raw<People | null>(null);
	let failed = $state(false);
	let chosen = $state<Tab | null>(null);
	const tab = $derived<Tab>(chosen ?? start);

	async function load() {
		failed = false;
		try {
			const response = await fetch(path, { credentials: 'same-origin' });
			if (!response.ok) throw new Error(String(response.status));
			people = await response.json();
		} catch {
			failed = true;
		}
	}

	$effect(() => {
		if (open && !people && !failed) load();
	});
	// Each opening starts on the row's tab.
	$effect(() => {
		if (open) chosen = null;
	});

	const tabs = $derived.by(() => {
		const list: { key: Tab; label: string }[] = [];
		if (!people || people.cast.length) {
			list.push({ key: 'characters', label: dt.characters }, { key: 'cast', label: dt.cast });
		}
		if (!people || people.crew.length) list.push({ key: 'crew', label: dt.crew });
		return list;
	});
	const departments = $derived.by(() => {
		const groups = new Map<string, People['crew']>();
		for (const person of people?.crew ?? []) {
			const name = person.department || ls.otherCrew;
			groups.set(name, [...(groups.get(name) ?? []), person]);
		}
		return [...groups].map(([name, list]) => ({ name, list }));
	});
</script>

{#snippet row(name: string, sub: string, picture: string | null, url: string | null)}
	<li>
		<svelte:element
			this={url ? 'a' : 'div'}
			class="ct-people-panel__row"
			{...url ? detailLink(url) : {}}
			onclick={url ? () => (open = false) : undefined}
		>
			<span class="ct-people-panel__photo">
				{#if picture}<img
						class="ct-fade-img"
						src={picture}
						alt=""
						width="48"
						height="72"
						loading="lazy"
						decoding="async"
						use:fadeIn
					/>{/if}
			</span>
			<span class="ct-people-panel__text">
				<span class="ct-people-panel__name">{name}</span>
				{#if sub}<span class="ct-people-panel__sub">{sub}</span>{/if}
			</span>
		</svelte:element>
	</li>
{/snippet}

<SidePanel bind:open title={ls.castAndCrew}>
	<div class="ct-people-panel__tabs" role="tablist">
		{#each tabs as item (item.key)}
			<button
				type="button"
				role="tab"
				class={['ct-people-panel__tab', item.key === tab && 'is-on']}
				aria-selected={item.key === tab}
				onclick={() => (chosen = item.key)}
			>
				{item.label}
				{#if people}<span class="ct-people-panel__count">
						{item.key === 'crew' ? people.crew.length : people.cast.length}
					</span>{/if}
			</button>
		{/each}
	</div>

	{#if failed}
		<p class="ct-people-panel__note">
			{ls.peopleFailed}
			<button type="button" class="ct-people-panel__retry" onclick={load}>{ls.tryAgain}</button>
		</p>
	{:else if !people}
		<ul class="ct-people-panel__list" aria-busy="true" aria-label={ls.loadingPeople}>
			{#each Array.from({ length: 8 }, (_, index) => index) as index (index)}
				<li class="ct-people-panel__row"><span class="ct-people-panel__photo ct-people-panel__ghost"></span></li>
			{/each}
		</ul>
	{:else if tab === 'crew'}
		{#each departments as group (group.name)}
			<section aria-label={group.name}>
				<h3 class="ct-people-panel__label">{group.name}</h3>
				<ul class="ct-people-panel__list">
					{#each group.list as person, index (`${group.name}-${index}`)}
						{@render row(person.name, person.role, person.image, person.url)}
					{/each}
				</ul>
			</section>
		{/each}
	{:else}
		<ul class="ct-people-panel__list">
			{#each people.cast as person, index (`${tab}-${index}`)}
				{#if tab === 'characters'}
					{@render row(
						person.role || person.name,
						person.role ? person.name : '',
						person.character_image || person.image,
						person.url
					)}
				{:else}
					{@render row(person.name, person.role, person.image, person.url)}
				{/if}
			{/each}
		</ul>
	{/if}
</SidePanel>

<style>
	.ct-people-panel__tabs {
		display: flex;
		gap: 6px;
		margin-top: -4px;
	}

	.ct-people-panel__tab {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		height: 34px;
		padding: 0 14px;
		border-radius: 999px;
		color: var(--color-muted);
		font-size: 14px;
		font-weight: 600;
		cursor: pointer;
	}

	.ct-people-panel__tab:hover {
		color: var(--color-text);
	}

	.ct-people-panel__tab.is-on {
		background: rgb(255 255 255 / 10%);
		color: var(--color-text);
	}

	.ct-people-panel__count {
		color: var(--color-muted);
		font-size: 12px;
		font-weight: 500;
	}

	.ct-people-panel__label {
		margin: 8px 0 2px;
		color: var(--color-muted);
		font-size: 12px;
		font-weight: 700;
		letter-spacing: 0.06em;
		text-transform: uppercase;
	}

	.ct-people-panel__row {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 8px 0;
		border-bottom: 1px solid rgb(255 255 255 / 7%);
	}

	a.ct-people-panel__row:hover .ct-people-panel__name {
		text-decoration: underline;
	}

	.ct-people-panel__photo {
		flex: none;
		width: 48px;
		height: 72px;
		overflow: hidden;
		border-radius: 8px;
		background: var(--color-surface);
	}

	.ct-people-panel__photo img {
		width: 100%;
		height: 100%;
		object-fit: cover;
	}

	.ct-people-panel__ghost {
		animation: ct-people-pulse 1.4s ease-in-out infinite;
	}

	@keyframes ct-people-pulse {
		50% {
			opacity: 0.5;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.ct-people-panel__ghost {
			animation: none;
		}
	}

	.ct-people-panel__text {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	.ct-people-panel__name {
		color: var(--color-text);
		font-size: 15px;
		font-weight: 600;
	}

	.ct-people-panel__sub {
		color: var(--color-muted);
		font-size: 13px;
	}

	.ct-people-panel__note {
		color: var(--color-muted);
		font-size: 14px;
	}

	.ct-people-panel__retry {
		margin-left: 6px;
		color: var(--color-text);
		font-weight: 600;
		text-decoration: underline;
		cursor: pointer;
	}
</style>
