<script lang="ts">
	import ExternalLink from '@lucide/svelte/icons/external-link';
	import type { DetailShell } from './api.ts';
	import { ls } from './lazyStrings.ts';
	import { dt } from './strings.ts';
	import SidePanel from './SidePanel.svelte';

	/**
	 * Every service the title is on in the user's region (the hero shows
	 * three): subscriptions first, then rent or buy, each opening the service,
	 * and TMDB's JustWatch page at the end.
	 */
	let { open = $bindable(false), watchOn }: { open?: boolean; watchOn: NonNullable<DetailShell['watch_on']> } =
		$props();
	// The user's Streaming Availability key merged its services and links into TMDB's.
	const direct = $derived(watchOn.listed_by === 'streaming_availability');
	const day = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', timeZone: 'UTC' });
</script>

<SidePanel bind:open title={dt.watchOn}>
	{#each [{ label: ls.streaming, chips: watchOn.subscription }, { label: ls.rentOrBuy, chips: watchOn.rent_buy }] as group (group.label)}
		{#if group.chips.length}
			<section class="ct-watch-panel__group" aria-label={group.label}>
				<h3 class="ct-watch-panel__label">{group.label}</h3>
				<ul class="ct-watch-panel">
					{#each group.chips as chip (chip.name)}
						<li>
							<svelte:element
								this={chip.url ? 'a' : 'span'}
								class="ct-watch-panel__row"
								href={chip.url}
								target={chip.url ? '_blank' : undefined}
								rel={chip.url ? 'noopener noreferrer' : undefined}
							>
								{#if chip.image}
									<img src={chip.image} alt="" width="40" height="40" loading="lazy" decoding="async" />
								{:else}
									<span class="ct-watch-panel__blank" aria-hidden="true"></span>
								{/if}
								<span class="ct-watch-panel__text">
									<span class="ct-watch-panel__name">{chip.name}</span>
									<span class="ct-watch-panel__offer">
										{chip.offer}{#if chip.quality}{' · '}{chip.quality}{/if}
									</span>
									{#if chip.price}<span class="ct-watch-panel__offer">{chip.price}</span>{/if}
									{#if chip.leaving}
										<span class="ct-watch-panel__leaving">{ls.leaving(day.format(new Date(chip.leaving)))}</span>
									{/if}
								</span>
								{#if chip.url}<ExternalLink class="size-4 text-muted" aria-hidden="true" />{/if}
							</svelte:element>
						</li>
					{/each}
				</ul>
			</section>
		{/if}
	{/each}
	{#if watchOn.link}
		<a class="ct-watch-panel__via" href={watchOn.link} target="_blank" rel="noopener noreferrer">
			{dt.viaJustWatch}
		</a>
	{/if}
	<!-- The credit the Streaming Availability API's terms ask for, when its key routes the links. -->
	{#if direct}
		<a
			class="ct-watch-panel__via"
			href="https://www.movieofthenight.com/about/api"
			target="_blank"
			rel="noopener noreferrer"
		>
			{ls.linksBy}
		</a>
	{/if}
</SidePanel>

<style>
	.ct-watch-panel__label {
		margin-bottom: 4px;
		color: var(--color-muted);
		font-size: 12px;
		font-weight: 700;
		letter-spacing: 0.06em;
		text-transform: uppercase;
	}

	.ct-watch-panel__row {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 10px 0;
		border-bottom: 1px solid rgb(255 255 255 / 7%);
	}

	.ct-watch-panel__row img,
	.ct-watch-panel__blank {
		flex: none;
		width: 40px;
		height: 40px;
		border-radius: 10px;
		/* Streaming Availability's logos are wordmarks, TMDB's squares. */
		object-fit: contain;
	}

	.ct-watch-panel__blank {
		background-color: var(--color-surface-strong);
	}

	.ct-watch-panel__leaving {
		color: var(--color-ct-paused);
		font-size: 13px;
	}

	.ct-watch-panel__text {
		display: flex;
		flex: 1;
		flex-direction: column;
		min-width: 0;
	}

	.ct-watch-panel__name {
		color: var(--color-text);
		font-size: 15px;
		font-weight: 600;
	}

	.ct-watch-panel__offer {
		color: var(--color-muted);
		font-size: 13px;
	}

	.ct-watch-panel__via {
		align-self: flex-start;
		color: var(--color-muted);
		font-size: 12px;
	}

	.ct-watch-panel__via:hover {
		color: var(--color-text-secondary);
	}
</style>
