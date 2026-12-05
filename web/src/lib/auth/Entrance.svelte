<script lang="ts">
	import './entrance.css';
	import Calendar from '@lucide/svelte/icons/calendar';
	import Bars from '@lucide/svelte/icons/chart-no-axes-column-increasing';
	import Check from '@lucide/svelte/icons/check';
	import Lock from '@lucide/svelte/icons/lock';
	import type { Snippet } from 'svelte';
	import emby from '#lib/assets/brands/emby.svg?no-inline';
	import jellyfin from '#lib/assets/brands/jellyfin.svg?no-inline';
	import kodi from '#lib/assets/brands/kodi.svg?no-inline';
	import plex from '#lib/assets/brands/plex.svg?no-inline';
	import stremio from '#lib/assets/brands/stremio.svg?no-inline';
	import trakt from '#lib/assets/brands/trakt.svg?no-inline';
	import logo from '#lib/assets/floppy-logo.png';
	import { at } from './strings.ts';

	/**
	 * The signed-out account pages' layout (entrance_v2.html, A15): the form
	 * over a dimmed wall of trending posters, with what Floppy does beside it
	 * on a wide screen.
	 */
	let {
		title,
		sub = '',
		posters = [],
		children
	}: { title: string; sub?: string; posters?: string[]; children: Snippet } = $props();

	// 12 columns by 6 rows; placeholder tiles until the server has posters.
	const TILES = 72;
	const tiles = $derived(
		Array.from({ length: TILES }, (_, index) => (posters.length ? posters[index % posters.length] : ''))
	);

	const FEATURES = [Check, Calendar, Bars, Lock];
	const BRANDS = [
		['Plex', plex],
		['Jellyfin', jellyfin],
		['Emby', emby],
		['Kodi', kodi],
		['Trakt', trakt],
		['Stremio', stremio]
	];
</script>

<div class="ct-entrance">
	<div class="ct-entrance-wall" aria-hidden="true">
		<div>
			{#each tiles as poster, index (index)}
				<span style:background-image={poster ? `url("${poster}")` : undefined}></span>
			{/each}
		</div>
	</div>

	<main class="ct-entrance-main">
		<div class="ct-entrance-form">
			<img src={logo} alt="Floppy" width="64" height="64" class="ct-entrance-mark" />
			<h1>{title}</h1>
			{#if sub}<p class="ct-entrance-sub">{sub}</p>{/if}
			{@render children()}
		</div>

		<aside class="ct-entrance-panel">
			<h2>{at.panelTitle}</h2>
			<ul>
				{#each at.features as [name, text], index (name)}
					{@const Icon = FEATURES[index]}
					<li>
						<span class="ct-entrance-feature"><Icon class="size-5" aria-hidden="true" /></span>
						<span><strong>{name}</strong>{text}</span>
					</li>
				{/each}
			</ul>
			<div class="ct-entrance-works">
				<span>{at.worksWith}</span>
				<span class="ct-entrance-brands">
					{#each BRANDS as [name, src] (name)}
						<span title={name}><img {src} alt={name} width="20" height="20" loading="lazy" /></span>
					{/each}
				</span>
				<span>{at.andMore}</span>
			</div>
		</aside>
	</main>

	<p class="ct-entrance-foot">{at.footer}{posters.length ? ` · ${at.artworkCredit}` : ''}</p>
</div>
