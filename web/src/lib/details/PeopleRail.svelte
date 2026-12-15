<script lang="ts">
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import type { components } from '#lib/api/client.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import { dt } from '#lib/details/strings.ts';
	import Row from '#lib/home/Row.svelte';
	import { detailLink } from './link.ts';

	type Person = components['schemas']['DetailPerson'];

	/**
	 * Characters / Cast / Crew (ct/detail_secondary.html): three title tabs
	 * over one rail. Characters lead with the role and show TVDB's picture of
	 * the character where there is one; Cast leads with the actor; Crew with
	 * the person and their job. When the full cast or crew is longer than the
	 * row, See All opens everyone in a side panel (`peoplePath`, its read).
	 */
	let { cast, crew, peoplePath = null }: { cast: Person[]; crew: Person[]; peoplePath?: string | null } = $props();
	let panelOpen = $state(false);
	// Loaded on the first See All, then kept: it closes with its animation and keeps the list.
	let panelUsed = $state(false);

	type Tab = 'characters' | 'cast' | 'crew';
	let chosen = $state<Tab | null>(null);
	const tab = $derived<Tab>(chosen ?? (cast.length ? 'characters' : 'crew'));
	const people = $derived(tab === 'crew' ? crew : cast);
	const tabs = $derived.by(() => {
		const list: { key: Tab; label: string }[] = [];
		if (cast.length) {
			list.push({ key: 'characters', label: dt.characters }, { key: 'cast', label: dt.cast });
		}
		if (crew.length) list.push({ key: 'crew', label: dt.crew });
		return list;
	});
</script>

<section aria-label={dt.cast}>
	<div class="ct-row-head ct-title-toggle" role="tablist">
		{#each tabs as item (item.key)}
			<button
				type="button"
				role="tab"
				class={['ct-row-title', item.key !== tab && 'is-off']}
				aria-selected={item.key === tab}
				onclick={() => (chosen = item.key)}
			>
				{item.label}
			</button>
		{/each}
		{#if peoplePath}
			<button type="button" class="ct-row-link" onclick={() => (panelOpen = panelUsed = true)}>
				{dt.seeAll}
				<ChevronRight class="size-4" aria-hidden="true" />
			</button>
		{/if}
	</div>
	<Row rowClass="ct-detail-rail" role="tabpanel" art=".ct-person-frame">
		{#each people as person, index (`${tab}-${index}`)}
			{@const picture = tab === 'characters' ? person.character_image || person.image : person.image}
			{@const primary = tab === 'characters' ? person.role || person.name : person.name}
			{@const secondary = tab === 'characters' ? (person.role ? person.name : '') : person.role}
			<article class="ct-person-card">
				<svelte:element
					this={person.url ? 'a' : 'div'}
					class="ct-person-link"
					{...person.url ? detailLink(person.url) : {}}
				>
					<span class="ct-person-frame">
						{#if picture}
							<img
								alt={primary}
								class="ct-fade-img"
								src={picture}
								width="185"
								height="278"
								loading="lazy"
								decoding="async"
								use:fadeIn
							/>
						{/if}
					</span>
					<span class="ct-person-primary">{primary}</span>
					{#if secondary}<span class="ct-person-secondary">{secondary}</span>{/if}
				</svelte:element>
			</article>
		{/each}
	</Row>
</section>

{#if peoplePath && panelUsed}
	{#await import('./PeoplePanel.svelte') then { default: PeoplePanel }}
		<PeoplePanel bind:open={panelOpen} path={peoplePath} start={tab} />
	{/await}
{/if}
