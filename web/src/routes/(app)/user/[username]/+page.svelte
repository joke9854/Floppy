<script lang="ts">
	import '#lib/styles/screen.css';
	import '#lib/lists/lists.css';
	import ListCard from '#lib/lists/ListCard.svelte';
	import { pf } from '#lib/profile/strings.ts';
	import type { PageProps } from './$types';

	/**
	 * A user's profile (P4-P3), as the Django page (lists/user_profile.html):
	 * their public lists in sections by tag, Untagged last. Read-only, signed
	 * in or out; the cards open the lists' web pages.
	 */
	let { data }: PageProps = $props();
	const screen = $derived(data.screen);
	// Untagged as the only group says nothing: its count joins the subtitle.
	const untaggedOnly = $derived(screen.sections.length === 1 && screen.sections[0].tag === 'Untagged');
</script>

<svelte:head><title>{pf.pageTitle(screen.username)}</title></svelte:head>

<main class="ct-profile mx-auto max-w-[1920px] px-4 pt-6 md:px-8 md:pt-8">
	<header class="ct-profile__head">
		<h1 class="ct-page-title">{screen.username}</h1>
		<p class="ct-page-sub">
			{pf.publicLists}{#if untaggedOnly}&nbsp;· {screen.sections[0].lists.length}{/if}
		</p>
	</header>

	{#each screen.sections as section, index (section.tag)}
		<section class="ct-profile__section" aria-labelledby="ct-profile-tag-{index}">
			{#if untaggedOnly}
				<h2 id="ct-profile-tag-{index}" class="sr-only">{section.tag}</h2>
			{:else}
				<div class="ct-profile__tag">
					<h2 id="ct-profile-tag-{index}">{section.tag}</h2>
					<span>{pf.listCount(section.lists.length)}</span>
				</div>
			{/if}
			<div class="ct-lists-grid">
				{#each section.lists as card (card.id)}
					<ListCard {card} />
				{/each}
			</div>
		</section>
	{:else}
		<section class="ct-lists-empty">
			<h2>{pf.emptyTitle}</h2>
			<p>{pf.emptyBody}</p>
		</section>
	{/each}
</main>

<style>
	.ct-profile__head {
		margin-bottom: 32px;
	}

	.ct-profile__section {
		margin-bottom: 24px;
	}

	.ct-profile__tag {
		display: flex;
		align-items: baseline;
		gap: 8px;
		margin-bottom: 16px;
	}

	.ct-profile__tag h2 {
		color: var(--color-text);
		font-size: 18px;
		font-weight: 600;
	}

	.ct-profile__tag span {
		color: var(--color-text-muted);
		font-size: 12px;
	}
</style>
