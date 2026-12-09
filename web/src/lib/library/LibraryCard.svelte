<script lang="ts">
	import Ellipsis from '@lucide/svelte/icons/ellipsis';
	import Star from '@lucide/svelte/icons/star';
	import type { Component } from 'svelte';
	import { detailLink } from '#lib/details/link.ts';
	import type { components } from '#lib/api/client.ts';
	import { fadeIn } from '#lib/media/fade.ts';
	import { STATUS_LOOKS } from '#lib/media/status.ts';
	import { t } from '#lib/strings.ts';
	import { cardActions, lazyComponent } from './lazy.ts';

	type Card = components['schemas']['LibraryCard'];
	type Choice = { value: string; label: string };

	/**
	 * A Library card (A3): the crisp poster (square for music and podcasts)
	 * with a status badge and an inset progress line, then the title with the
	 * user's rating, the subtitle ("S2 E5 next" or the status) and the value
	 * the list is sorted by. B5 adds the card's actions (Edit tracking, Add to
	 * list, History): the page's hover buttons with a mouse, a "⋯" menu on
	 * touch screens; and the Next ep pill. In Select mode a tap selects. Art
	 * that does not load shows its type's icon.
	 */
	let {
		card,
		lists = [],
		selecting = false,
		selected = false,
		ontoggle,
		onnotice,
		menu = true
	}: {
		card: Card;
		lists?: Choice[];
		selecting?: boolean;
		selected?: boolean;
		ontoggle?: (key: number) => void;
		onnotice?: (message: string) => void;
		/** The card's menu; off for a signed-out visitor (P4-P4), who has nothing to track. */
		menu?: boolean;
	} = $props();

	const look = $derived(card.status ? STATUS_LOOKS[card.status] : undefined);

	type MenuProps = {
		title: string;
		track: Card['track'];
		url: string;
		historyUrl: string;
		lists: Choice[];
		itemId: number;
		onnotice?: (message: string) => void;
		initialOpen?: boolean;
	};
	let Menu = $state<Component<MenuProps> | null>(null);
	let openOnLoad = $state(false);
	function loadMenu(open = false) {
		if (open) openOnLoad = true;
		lazyComponent<MenuProps>('card-menu', () => import('./CardMenu.svelte')).then((menu) => {
			Menu = menu;
		});
	}

	// The hover buttons: fetched on the first mouse hover or keyboard focus.
	let Actions = $state<Component<MenuProps> | null>(null);
	function loadActions() {
		if (menu && !Actions) cardActions<MenuProps>().then((actions) => (Actions = actions));
	}

	// Art that did not load: its type's icon (ArtBlank), fetched only then.
	let Blank = $state<Component<{ type: string }> | null>(null);
	function artFailed() {
		lazyComponent<{ type: string }>('art-blank', () => import('#lib/details/ArtBlank.svelte')).then(
			(blank) => (Blank = blank)
		);
	}
</script>

<article
	class={['ct-library-card', selecting && 'is-selecting', selected && 'is-selected']}
	data-media-type={card.media_type}
	data-shape={card.shape}
	onpointerenter={(event) => event.pointerType === 'mouse' && loadActions()}
	onfocusin={loadActions}
>
	{#if selecting}
		<button type="button" class="ct-library-select" aria-pressed={selected} onclick={() => ontoggle?.(card.key)}>
			<span class="ct-library-poster">
				{#if Blank}
					<Blank type={card.media_type} />
				{:else}
					<img alt="" src={card.poster} loading="lazy" decoding="async" />
				{/if}
				<span class="ct-select-mark" aria-hidden="true"></span>
			</span>
			{@render heading()}
		</button>
	{:else}
		<a {...detailLink(card.url)}>
			<span class="ct-library-poster">
				{#if Blank}
					<Blank type={card.media_type} />
				{:else}
					<img
						alt={card.title}
						class="ct-fade-img"
						src={card.poster}
						srcset={card.poster_srcset || undefined}
						sizes={card.poster_srcset ? '(min-width: 30rem) 170px, 33vw' : undefined}
						width="342"
						height={card.shape === 'square' ? 342 : 513}
						loading="lazy"
						decoding="async"
						use:fadeIn={artFailed}
					/>
				{/if}
				{#if card.progress}
					<span class={['ct-library-progress', card.progress.paused && 'is-paused']} aria-hidden="true">
						<span style:width="{card.progress.percent}%"></span>
					</span>
				{/if}
			</span>
			{@render heading()}
			{#if card.detail}<span class="ct-library-detail">{card.detail}</span>{/if}
		</a>
		{#if menu && Actions}
			<Actions
				title={card.title}
				track={card.track}
				url={card.url}
				historyUrl={card.history_url}
				{lists}
				itemId={card.key}
				{onnotice}
			/>
		{/if}
		{#if card.next_episode_url}
			<a class="ct-next-ep" {...detailLink(card.next_episode_url)} title={t.jumpToNextEpisode}>
				{t.nextEp}
			</a>
		{/if}
		{#if !menu}
			<!-- Signed out: no Track, Add to list or History. -->
		{:else if Menu}
			<Menu
				title={card.title}
				track={card.track}
				url={card.url}
				historyUrl={card.history_url}
				{lists}
				itemId={card.key}
				{onnotice}
				initialOpen={openOnLoad}
			/>
		{:else}
			<button
				type="button"
				class="ct-card-menu"
				aria-label={t.cardActions(card.title)}
				aria-haspopup="menu"
				onpointerenter={() => loadMenu()}
				onfocus={() => loadMenu()}
				onclick={() => loadMenu(true)}
			>
				<Ellipsis class="size-4" aria-hidden="true" />
			</button>
		{/if}
	{/if}
	{#if look}
		<span class="ct-status-badge" data-status={look.slug} title={card.status}>
			<look.icon class="size-[13px]" strokeWidth={2.5} aria-hidden="true" />
			<span class="sr-only">{card.status}</span>
		</span>
	{/if}
</article>

{#snippet heading()}
	<span class="ct-library-heading">
		<span class="ct-library-title">{card.title}</span>
		{#if card.rating}
			<span class="ct-library-rating" title={t.rating}>
				<Star class="size-3" aria-hidden="true" /><span class="sr-only">{t.rating}</span>{card.rating}
			</span>
		{/if}
	</span>
	<span class="ct-library-sub">{card.subtitle}</span>
{/snippet}
