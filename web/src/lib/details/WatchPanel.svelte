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
								<img src={chip.image} alt="" width="40" height="40" loading="lazy" decoding="async" />
								<span class="ct-watch-panel__text">
									<span class="ct-watch-panel__name">{chip.name}</span>
									<span class="ct-watch-panel__offer">{chip.offer}</span>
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

	.ct-watch-panel__row img {
		flex: none;
		width: 40px;
		height: 40px;
		border-radius: 10px;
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
