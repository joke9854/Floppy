<script lang="ts">
	import './rating.css';
	import Star from '@lucide/svelte/icons/star';
	import { DropdownMenu } from 'bits-ui';
	import { djangoForm } from '#lib/csrf.ts';
	import { notify } from '#lib/track/open.svelte.ts';
	import { dt } from './strings.ts';

	/**
	 * "★ Add rating" beside the scores (detail_score_chip.html): a 1 to 5 or
	 * 1 to 10 picker in place; picking the current score clears it, as the
	 * page's toggle does.
	 */
	let { score, url, max }: { score: number | null; url: string; max: number } = $props();

	// The score on screen: the picked one until the page's data catches up.
	let picked = $state<{ from: number | null; value: number | null } | null>(null);
	const shown = $derived(picked && picked.from === score ? picked.value : score);
	let hover = $state<number | null>(null);

	async function pick(value: number) {
		const before = shown;
		const next = before === value ? null : value;
		picked = { from: score, value: next };
		try {
			const response = await djangoForm(url, { score: String(value), toggle: 'true' });
			if (!response.ok) throw new Error(String(response.status));
		} catch {
			picked = { from: score, value: before };
			notify(dt.actionFailed);
		}
	}

	const label = (value: number | null) => (value === null ? '' : max === 5 ? `${value}/5` : String(value));
</script>

<DropdownMenu.Root onOpenChange={() => (hover = null)}>
	<DropdownMenu.Trigger class={['ct-score ct-rating-chip', shown !== null && 'is-rated']}>
		<span class="ct-rating-chip__star" aria-hidden="true"><Star class="size-3.5" /></span>
		<span class="sr-only">{dt.yourScore}</span>
		{#if shown !== null}<span class="ct-score__rating">{label(shown)}</span>{/if}
		<span class="ct-score__count">{shown === null ? dt.addRating : dt.editRating}</span>
	</DropdownMenu.Trigger>
	<DropdownMenu.Portal>
		<DropdownMenu.Content
			side="bottom"
			align="start"
			sideOffset={8}
			class="ct-menu ct-rating-menu z-50 outline-none"
			onpointerleave={() => (hover = null)}
		>
			{#each Array.from({ length: max }, (_, index) => index + 1) as value (value)}
				<DropdownMenu.Item
					class={['ct-rating-menu__item', value <= (hover ?? shown ?? 0) && 'is-on']}
					aria-label={dt.ratingOf(value, max)}
					onpointerenter={() => (hover = value)}
					onSelect={() => pick(value)}
				>
					<Star class="size-5" aria-hidden="true" />
					<span>{value}</span>
				</DropdownMenu.Item>
			{/each}
		</DropdownMenu.Content>
	</DropdownMenu.Portal>
</DropdownMenu.Root>
