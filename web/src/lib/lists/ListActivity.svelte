<script lang="ts">
	import './list-extras.css';
	import './lists.css';
	import Bell from '@lucide/svelte/icons/bell';
	import Pencil from '@lucide/svelte/icons/pencil';
	import Plus from '@lucide/svelte/icons/plus';
	import User from '@lucide/svelte/icons/user';
	import X from '@lucide/svelte/icons/x';
	import { detailLink } from '#lib/details/link.ts';
	import Dialog from '#lib/ui/Dialog.svelte';
	import { ld } from './strings.ts';
	import { fadeIn } from '#lib/media/fade.ts';

	/** A list's Activity History (list_activity.html, the latest 100) as a dialog on the list page. */
	let { open = $bindable(false), url }: { open?: boolean; url: string } = $props();

	type Activity = {
		id: number;
		type: string;
		description: string;
		timestamp: string;
		ago: string;
		item: { title: string; href: string; image: string } | null;
	};
	let rows = $state<Activity[] | null>(null);
	let failed = $state(false);

	// The page's icon and colour for each kind of change (list_activity.html).
	const KINDS: Record<string, { icon: typeof Plus; tone: string }> = {
		item_added: { icon: Plus, tone: 'is-added' },
		recommendation_approved: { icon: Plus, tone: 'is-added' },
		item_removed: { icon: X, tone: 'is-removed' },
		recommendation_denied: { icon: X, tone: 'is-removed' },
		list_edited: { icon: Pencil, tone: 'is-edited' },
		collaborator_added: { icon: User, tone: '' },
		collaborator_removed: { icon: User, tone: '' }
	};

	$effect(() => {
		if (!open) return;
		failed = false;
		fetch(url, { credentials: 'same-origin', headers: { accept: 'application/json' } })
			.then(async (response) => {
				if (!response.ok) throw new Error(String(response.status));
				rows = ((await response.json()) as { activities: Activity[] }).activities;
			})
			.catch(() => (failed = true));
	});
</script>

<Dialog bind:open title={ld.activityTitle} closeLabel={ld.close} sheet medium>
	{#if rows === null}
		<p class="ct-list-dialog__note">{failed ? ld.failed : ld.loading}</p>
	{:else if rows.length === 0}
		<div class="ct-list-dialog__empty">
			<h3>{ld.noActivity}</h3>
			<p>{ld.noActivityHint}</p>
		</div>
	{:else}
		<ul class="ct-list-dialog__rows">
			{#each rows as row (row.id)}
				{@const kind = KINDS[row.type] ?? { icon: Bell, tone: '' }}
				<li class="ct-list-activity">
					<span class={['ct-list-activity__icon', kind.tone]}><kind.icon class="size-5" aria-hidden="true" /></span>
					<div class="ct-list-dialog__body">
						<span class="ct-list-dialog__text">{row.description}</span>
						<span class="ct-list-dialog__meta">{row.timestamp} · {row.ago}</span>
					</div>
					{#if row.item}
						<a {...detailLink(row.item.href)} class="ct-list-dialog__poster is-small">
							<img class="ct-fade-img" src={row.item.image} alt="" loading="lazy" use:fadeIn />
						</a>
					{/if}
				</li>
			{/each}
		</ul>
	{/if}
</Dialog>
