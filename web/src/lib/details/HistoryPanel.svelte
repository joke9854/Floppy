<script lang="ts">
	import './sections.css';
	import Check from '@lucide/svelte/icons/check';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import Trash2 from '@lucide/svelte/icons/trash-2';
	import { invalidateAll } from '$app/navigation';
	import { djangoWrite } from '#lib/csrf.ts';
	import { detailHref } from '#lib/shell/nav.ts';
	import { t } from '#lib/strings.ts';
	import type { DetailSections } from './api.ts';
	import { ls } from './lazyStrings.ts';
	import { dt } from './strings.ts';
	import SidePanel from './SidePanel.svelte';

	/**
	 * The poster's watched badge ("Watched · 2", as Trakt's), which opens the
	 * movie's watches in a panel on the right (Trakt's history drawer): each
	 * watch with its exact time and rating, newest first, and Delete with a
	 * confirm step. Deleting the only entry removes the movie from the library,
	 * so that confirm says so. `onchange` reloads the hero; the sections reload too.
	 */
	let {
		plays,
		historyUrl,
		deletePath,
		onchange
	}: {
		plays: DetailSections['plays'];
		historyUrl: string;
		/** The media's history API path; the play's id follows. */
		deletePath: string;
		onchange: () => void;
	} = $props();

	let open = $state(false);
	let asking = $state<number | null>(null);
	const watched = $derived(plays.filter((play) => play.status === 'Completed').length);
	let busy = $state(false);
	let failed = $state(false);

	async function remove(id: number) {
		busy = true;
		failed = false;
		try {
			const response = await djangoWrite(`${deletePath}${id}/`, 'DELETE');
			if (!response.ok) throw new Error(String(response.status));
			asking = null;
			onchange();
			void invalidateAll();
		} catch {
			failed = true;
		} finally {
			busy = false;
		}
	}
</script>

<button type="button" class="ct-poster-watched" onclick={() => (open = true)}>
	{#if watched}<Check class="size-3.5" aria-hidden="true" />{/if}
	{watched ? ls.watchedTimes(watched) : plays[0].label}
</button>

<SidePanel bind:open title={ls.watchHistory}>
	<a class="ct-history-panel__all" href={detailHref(historyUrl)}>
		{t.history}
		<ChevronRight class="size-4" aria-hidden="true" />
	</a>
	<ul class="ct-history-panel">
		{#each plays as play (play.id)}
			<li class="ct-history-panel__row">
				<span class={['ct-play__icon', play.status === 'Completed' && 'is-done']} aria-hidden="true">
					{#if play.status === 'Completed'}<Check class="size-4" />{:else}<ChevronRight class="size-4" />{/if}
				</span>
				<span class="ct-play__text">
					<span class="ct-play__title">{play.when}</span>
					<span class="ct-play__sub">{play.label}{play.score !== null ? ` · ${dt.rated(play.score)}` : ''}</span>
				</span>
				{#if asking !== play.id}
					<button
						type="button"
						class="ct-btn-quiet ct-btn-icon"
						aria-label={ls.deleteWatch(play.when)}
						title={dt.delete}
						onclick={() => ((asking = play.id), (failed = false))}
					>
						<Trash2 class="size-4" aria-hidden="true" />
					</button>
				{/if}
				{#if asking === play.id}
					<div class="ct-history-panel__ask" role="group" aria-label={ls.deleteWatch(play.when)}>
						<p>{plays.length === 1 ? ls.deleteLastWatchAsk : ls.deleteWatchAsk}</p>
						<div class="ct-history-panel__buttons">
							<button type="button" class="ct-btn-quiet" onclick={() => (asking = null)}>{ls.keepWatch}</button>
							<button
								type="button"
								class="ct-btn-quiet ct-history-panel__delete"
								disabled={busy}
								onclick={() => remove(play.id)}
							>
								{dt.delete}
							</button>
						</div>
					</div>
				{/if}
			</li>
		{/each}
	</ul>
	{#if failed}<p class="ct-detail-problem" role="alert">{ls.deleteWatchFailed}</p>{/if}
</SidePanel>

<style>
	:global(.ct-detail-poster) {
		position: relative;
	}

	.ct-poster-watched {
		position: absolute;
		/* Across the poster's bottom edge, as Trakt's. */
		bottom: -13px;
		left: 50%;
		display: inline-flex;
		align-items: center;
		gap: 5px;
		padding: 5px 11px;
		border-radius: 999px;
		background-color: rgb(12 12 16 / 72%);
		backdrop-filter: blur(10px);
		color: var(--color-text);
		font-size: 12px;
		font-weight: 700;
		text-transform: uppercase;
		transform: translateX(-50%);
		white-space: nowrap;
	}

	.ct-history-panel__all {
		display: inline-flex;
		align-self: flex-start;
		align-items: center;
		gap: 2px;
		margin-top: -8px;
		color: var(--color-accent);
		font-size: 14px;
		font-weight: 600;
	}

	.ct-history-panel {
		display: flex;
		flex-direction: column;
	}

	.ct-history-panel__row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 12px;
		padding: 12px 0;
		border-bottom: 1px solid rgb(255 255 255 / 7%);
	}

	.ct-history-panel__row :global(.ct-play__text) {
		flex: 1;
		min-width: 0;
	}

	.ct-history-panel__ask {
		display: flex;
		width: 100%;
		flex-direction: column;
		gap: 10px;
		padding: 12px;
		border-radius: var(--radius-ct-md);
		background-color: rgb(255 255 255 / 5%);
		font-size: 14px;
	}

	.ct-history-panel__delete {
		background-color: #d9363e;
		color: #fff;
	}

	.ct-history-panel__buttons {
		display: flex;
		justify-content: flex-end;
		gap: 8px;
	}
</style>
