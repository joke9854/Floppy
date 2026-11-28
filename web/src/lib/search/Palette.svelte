<script lang="ts">
	import { Dialog } from 'bits-ui';
	import SearchIcon from '@lucide/svelte/icons/search';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { BASE } from '#lib/paths.ts';
	import { isAppHref } from '#lib/shell/nav.ts';
	import { palette } from './palette.svelte.ts';
	import {
		onlineHref,
		paletteOptions,
		paletteUrl,
		type PaletteOption,
		type PaletteResults
	} from './palette.ts';
	import { pl } from './strings.ts';
	import './palette.css';

	/**
	 * The shell's search palette (P4-M2), as the Django shell's Ctrl/Cmd+K
	 * palette: pages whose name matches, saved-library matches, and the
	 * online search on the web Search page. Arrow keys move the highlighted
	 * option and Enter follows it; with nothing highlighted Enter searches
	 * online.
	 */
	let query = $state('');
	let results = $state.raw<PaletteResults | null>(null);
	let failed = $state(false);
	let active = $state(-1);
	let input = $state<HTMLInputElement | null>(null);
	let list = $state<HTMLElement | null>(null);
	let timer: ReturnType<typeof setTimeout> | undefined;
	let ticket = 0;

	// The type the online search uses: the Search page's own, else the
	// server's choice (the user's last search type).
	function mediaType(): string {
		const url = page.url;
		return url.pathname.startsWith(`${BASE}/search`) ? (url.searchParams.get('media_type') ?? '') : '';
	}

	const options = $derived(
		results ? paletteOptions(results, pl.online(results.query, results.media_type_label)) : []
	);

	async function load(q: string) {
		const mine = ++ticket;
		try {
			const response = await fetch(paletteUrl(q, mediaType()), {
				credentials: 'same-origin',
				headers: { accept: 'application/json' }
			});
			if (!response.ok) throw new Error(String(response.status));
			const body = (await response.json()) as PaletteResults;
			if (mine !== ticket) return;
			results = body;
			failed = false;
			active = q && options.length ? 0 : -1;
		} catch {
			if (mine !== ticket) return;
			results = null;
			failed = true;
			active = -1;
		}
	}

	function typed(next: string) {
		query = next;
		clearTimeout(timer);
		timer = setTimeout(() => load(next.trim()), 150);
	}

	$effect(() => {
		if (palette.open) {
			query = '';
			results = null;
			failed = false;
			active = -1;
			load('');
		} else {
			clearTimeout(timer);
			ticket++;
		}
	});

	function follow(href: string) {
		palette.open = false;
		if (isAppHref(href)) goto(href);
		else window.location.assign(href);
	}

	function move(step: number) {
		const count = options.length;
		if (!count) return;
		active = (active + step + count) % count;
		const id = options[active].id;
		list?.querySelector(`#${id}`)?.scrollIntoView({ block: 'nearest' });
	}

	function keydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
			event.preventDefault();
			move(event.key === 'ArrowDown' ? 1 : -1);
		} else if (event.key === 'Enter') {
			event.preventDefault();
			const target = options[active] ?? options.find((option) => option.kind === 'online');
			const q = query.trim();
			if (target) follow(target.href);
			else if (q) follow(onlineHref(q, mediaType()));
		}
	}

	function clicked(event: MouseEvent, option: PaletteOption) {
		if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
		event.preventDefault();
		follow(option.href);
	}

	function heading(i: number): string | null {
		const option = options[i];
		if (option.kind === 'online') return null;
		const group = option.kind === 'library' ? pl.library : option.group;
		const previous = options[i - 1];
		const previousGroup = previous ? (previous.kind === 'library' ? pl.library : previous.group) : null;
		return group !== previousGroup ? group : null;
	}
</script>

<Dialog.Root bind:open={palette.open}>
	<Dialog.Portal>
		<Dialog.Overlay class="ct-palette__backdrop" />
		<Dialog.Content
			class="ct-palette"
			aria-label={pl.label}
			onOpenAutoFocus={(event) => {
				event.preventDefault();
				input?.focus();
			}}
		>
			<Dialog.Title class="sr-only">{pl.label}</Dialog.Title>
			<div class="ct-palette__field">
				<SearchIcon class="size-5 shrink-0" aria-hidden="true" />
				<input
					bind:this={input}
					type="search"
					value={query}
					autocomplete="off"
					spellcheck="false"
					role="combobox"
					aria-expanded="true"
					aria-controls="ct-palette-results"
					aria-autocomplete="list"
					aria-activedescendant={options[active]?.id}
					placeholder={pl.placeholder}
					oninput={(event) => typed(event.currentTarget.value)}
					onkeydown={keydown}
				/>
				<kbd class="ct-palette__kbd">Esc</kbd>
			</div>
			<div
				bind:this={list}
				id="ct-palette-results"
				class="ct-palette__results"
				role="listbox"
				aria-label={pl.results}
			>
				{#each options as option, i (option.id)}
					{@const group = heading(i)}
					{#if group}
						<div class="ct-palette__group" role="presentation">{group}</div>
					{/if}
					<a
						href={option.href}
						id={option.id}
						role="option"
						aria-selected={i === active}
						class="ct-palette__option"
						class:ct-palette__online={option.kind === 'online'}
						onmousemove={() => (active = i)}
						onclick={(event) => clicked(event, option)}
					>
						{#if option.kind === 'library'}
							{#if option.image}
								<img
									src={option.image}
									alt=""
									loading="lazy"
									decoding="async"
									width="28"
									height="42"
									class="ct-palette__poster"
								/>
							{:else}
								<span class="ct-palette__poster" aria-hidden="true"></span>
							{/if}
						{:else if option.kind === 'online'}
							<SearchIcon class="size-4 shrink-0" aria-hidden="true" />
						{/if}
						<span class="min-w-0 flex-1">
							<span class="block truncate">{option.title}</span>
							{#if option.subtitle}<span class="ct-palette__meta">{option.subtitle}</span>{/if}
						</span>
					</a>
				{/each}
				{#if failed}
					<p class="ct-palette__empty">{pl.failed}</p>
				{:else if results?.query && !results.library.length && !results.pages.length}
					<p class="ct-palette__empty">{pl.empty}</p>
				{/if}
			</div>
		</Dialog.Content>
	</Dialog.Portal>
</Dialog.Root>
