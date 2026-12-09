<script lang="ts">
	import BookOpen from '@lucide/svelte/icons/book-open';
	import Check from '@lucide/svelte/icons/check';
	import Clock from '@lucide/svelte/icons/clock';
	import Gamepad from '@lucide/svelte/icons/gamepad-2';
	import Repeat from '@lucide/svelte/icons/repeat';
	import type { Component } from 'svelte';
	import { MEDIA_ICONS } from '#lib/shell/nav.ts';
	import { combinedBars, consumptionTiles, ratingBars, SLUG_LABEL, statusSlices, TYPE_COLOR } from './charts.ts';
	import Donut from './Donut.svelte';
	import StackedBars from './StackedBars.svelte';
	import Stars from './Stars.svelte';
	import './charts.css';
	import { cs } from './chart-strings.ts';
	import { st } from './strings.ts';
	import type { StatisticsScreen } from './types.ts';

	/**
	 * H2, below Activity History: Hours by Month, Day of Week and Time of
	 * Day, the consumption tiles, Status Composition, Rating Distribution,
	 * Status Breakdown and Average Rating, each for the picked type.
	 */
	let { screen, mediaType }: { screen: StatisticsScreen; mediaType: string } = $props();

	const charts = $derived(screen.charts);
	// Every month (slanted) and weekday labelled, the hours every two, as the page.
	const combined = $derived([
		{ title: cs.byMonth, bars: combinedBars(charts.combined.by_month, mediaType), every: 1, slant: true },
		{ title: cs.byWeekday, bars: combinedBars(charts.combined.by_weekday, mediaType), every: 1, slant: false },
		{ title: cs.byTime, bars: combinedBars(charts.combined.by_time_of_day, mediaType), every: 2, slant: true }
	]);
	const TILE_ICONS: Record<string, Component> = {
		clock: Clock,
		gamepad: Gamepad,
		'book-open': BookOpen,
		repeat: Repeat,
		checkmark: Check
	};
	const SLUG_OF = Object.fromEntries(Object.entries(SLUG_LABEL).map(([slug, name]) => [name, slug]));
	const tiles = $derived(consumptionTiles(charts.consumption[mediaType]));
	const slices = $derived(statusSlices(charts.status, mediaType));
	const statusTotal = $derived(slices.reduce((sum, slice) => sum + slice.value, 0));
	const ratings = $derived(ratingBars(charts.ratings, mediaType));
	const typeLabel = $derived(SLUG_LABEL[mediaType] ?? '');
	// Status Breakdown: only the statuses in use, busiest type first, Total
	// before the statuses (statistics-charts.js drawStatusBreakdown).
	const columns = $derived(
		charts.status.series
			.map((series, index) => ({ ...series, index }))
			.filter((series) => series.values.some((value) => value > 0))
	);
	const rows = $derived(
		charts.status.labels
			.map((label, index) => {
				const values = columns.map((series) => series.values[index] || 0);
				return { label, slug: SLUG_OF[label] ?? '', values, total: values.reduce((a, b) => a + b, 0) };
			})
			.filter((row) => (mediaType === 'all' || row.label === typeLabel) && row.total > 0)
			.sort((a, b) => b.total - a.total)
	);
	const average = $derived(
		screen.media_types
			.filter((option) => option.value !== 'all' && (mediaType === 'all' || option.value === mediaType))
			.map((option) => {
				const summary = screen.summaries[option.value];
				return {
					label: option.label,
					slug: option.value,
					score: summary?.has_score ? Number(summary.average_score) : null,
					color: TYPE_COLOR[option.value] ?? '#9ca3af'
				};
			})
			.filter(
				(row): row is { label: string; slug: string; score: number; color: string } =>
					row.score !== null && !Number.isNaN(row.score)
			)
			.sort((a, b) => b.score - a.score)
	);
	const count = (value: number) => value.toLocaleString('en-US');
</script>

<div class="ct-stats-grid3">
	{#each combined as chart (chart.title)}
		<section class="ct-stats-card">
			<h2 class="ct-stats-card__title is-spaced">{chart.title}</h2>
			{#if chart.bars}
				<StackedBars
					bars={chart.bars}
					unit={st.hours.toLowerCase()}
					label={chart.title}
					width={360}
					labelEvery={chart.every}
					slant={chart.slant}
				/>
			{:else}
				<p class="ct-stats-none">{cs.noFilterData}</p>
			{/if}
		</section>
	{/each}
</div>

{#if tiles.length}
	<div class="ct-stats-tiles">
		{#each tiles as tile, index (index)}
			{@const Icon = TILE_ICONS[tile.icon] ?? Clock}
			<div class={['ct-stat-card', tile.bonus && 'is-bonus']}>
				<span class={['ct-stat-card__icon', tile.bonus ? 'is-green' : 'is-blue']}>
					<Icon class="size-5" aria-hidden="true" />
				</span>
				<div>
					<h3>{tile.label}</h3>
					<p class="ct-stat-card__value">{tile.value}</p>
					{#if tile.caption}<p class="ct-stat-card__sub">{tile.caption}</p>{/if}
				</div>
			</div>
		{/each}
	</div>
{/if}

<div class="ct-stats-grid2">
	<section class="ct-stats-card">
		<h2 class="ct-stats-card__title">{cs.statusComposition}</h2>
		<p class="ct-stats-card__sub is-spaced">
			{mediaType === 'all' ? cs.statusCompositionSub : cs.statusOf(typeLabel)}
		</p>
		{#if slices.length}
			<Donut {slices} total={count(statusTotal)} caption={cs.totalItems} format={count} label={cs.statusComposition} />
		{:else}
			<p class="ct-stats-none">{cs.noStatus}</p>
		{/if}
	</section>
	<section class="ct-stats-card">
		<h2 class="ct-stats-card__title">{cs.ratingDistribution}</h2>
		<p class="ct-stats-card__sub is-spaced">{cs.ratingDistributionSub(count(ratings.total))}</p>
		{#if ratings.total}
			<StackedBars
				bars={ratings.bars}
				unit={cs.items}
				label={cs.ratingDistribution}
				width={480}
				integer
				labelEvery={1}
				counts
			/>
		{:else}
			<p class="ct-stats-none">{mediaType === 'all' ? cs.noRatings : cs.noRatingsFilter}</p>
		{/if}
	</section>
</div>

<div class="ct-stats-grid3 is-wide-first">
	<section class="ct-stats-card">
		<h2 class="ct-stats-card__title">{cs.statusBreakdown}</h2>
		<p class="ct-stats-card__sub is-spaced">
			{mediaType === 'all' ? cs.statusBreakdownSub : cs.statusCounts(typeLabel)}
		</p>
		{#if rows.length}
			<div class="ct-stats-table-scroll">
				<table class="ct-stats-table">
					<thead>
						<tr>
							<th><span class="sr-only">{cs.typeColumn}</span></th>
							<th>{cs.totalColumn}</th>
							{#each columns as series (series.index)}
								<th style:color={series.color}>{series.label}</th>
							{/each}
						</tr>
					</thead>
					<tbody>
						{#each rows as row (row.label)}
							{@const Icon = MEDIA_ICONS[row.slug]}
							<tr>
								<th scope="row">
									<span class="ct-stats-table__type">
										{#if Icon}<Icon
												class="size-4"
												style="color: {TYPE_COLOR[row.slug] ?? '#9ca3af'}"
												aria-hidden="true"
											/>{/if}
										{row.label}
									</span>
								</th>
								<td class="is-total">{count(row.total)}</td>
								{#each row.values as value, index (index)}
									{@const series = columns[index]}
									<td style:color={series.color}>
										{#if series.label === 'Completed'}
											<span class="ct-stats-table__done">
												<span class="ct-stats-table__bar" aria-hidden="true">
													<i style:width="{(value / row.total) * 100}%" style:background-color={series.color}></i>
												</span>
												{count(value)}
											</span>
										{:else}
											{count(value)}
										{/if}
									</td>
								{/each}
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{:else}
			<p class="ct-stats-none">{cs.noStatus}</p>
		{/if}
	</section>
	<section class="ct-stats-card">
		<h2 class="ct-stats-card__title">{st.averageRating}</h2>
		<p class="ct-stats-card__sub is-spaced">{cs.averageRatingSub}</p>
		{#if average.length}
			<ul class="ct-stats-avg">
				{#each average as row (row.label)}
					{@const Icon = MEDIA_ICONS[row.slug]}
					<li>
						<span class="ct-stats-avg__label">
							{#if Icon}<Icon class="size-4" style="color: {row.color}" aria-hidden="true" />{/if}
							<span>{row.label}</span>
						</span>
						<Stars value={row.score} max={screen.rating_scale_max} color={row.color} />
						<span class="ct-stats-avg__score">{row.score.toFixed(1)}</span>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="ct-stats-none">{cs.noRatings}</p>
		{/if}
	</section>
</div>
