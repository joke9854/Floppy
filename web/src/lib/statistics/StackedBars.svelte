<script lang="ts">
	import { niceScale } from './charts.ts';
	import type { Bars } from './types.ts';

	/**
	 * A stacked bar chart in plain SVG (the page draws these with Chart.js,
	 * which the web budget cannot carry): one bar per label, a segment per
	 * series in its colour, a y axis in `unit`, and the values on hover.
	 * `integer` keeps a count axis whole; `labelEvery` labels every nth bar
	 * (by default as many as fit); `slant` tilts the labels; `counts` writes
	 * "n (p%)" over each bar, as Rating Distribution does.
	 */
	let {
		bars,
		unit,
		label,
		width = 720,
		integer = false,
		labelEvery = 0,
		slant = false,
		counts = false
	}: {
		bars: Bars;
		unit: string;
		label: string;
		width?: number;
		integer?: boolean;
		labelEvery?: number;
		slant?: boolean;
		counts?: boolean;
	} = $props();

	const HEIGHT = 220;
	const AXIS = 40;
	const BOTTOM = $derived(slant ? 44 : 28);
	const TOP = $derived(counts ? 28 : 0);

	// `width` is the drawing width; the SVG scales to its card (no resize
	// observer), so narrow cards pass a smaller one to keep the text legible.
	const totals = $derived(
		bars.labels.map((_, index) => bars.series.reduce((sum, series) => sum + (series.values[index] || 0), 0))
	);
	const scale = $derived(niceScale(Math.max(0, ...totals), integer));
	const max = $derived(scale.max);
	const ticks = $derived(scale.ticks);
	const sum = $derived(totals.reduce((a, b) => a + b, 0) || 1);
	const plot = $derived(Math.max(1, width - AXIS));
	const slot = $derived(plot / Math.max(1, bars.labels.length));
	const barWidth = $derived(Math.max(2, Math.min(36, slot * 0.7)));
	// At most ~8 labels along the bottom, as Chart.js thins its ticks.
	const step = $derived(labelEvery || Math.max(1, Math.ceil(bars.labels.length / Math.max(1, Math.floor(plot / 72)))));

	const y = (value: number) => TOP + (HEIGHT - BOTTOM - TOP) * (1 - value / max);

	function describe(index: number): string {
		const parts = bars.series
			.filter((series) => series.values[index])
			.map((series) => `${series.label}: ${format(series.values[index])} ${unit}`);
		return [bars.labels[index], ...parts].join('\n');
	}

	const format = (value: number) => value.toLocaleString('en-US', { maximumFractionDigits: 1 });
</script>

<div class="ct-stats-bars">
	<svg viewBox="0 0 {width} {HEIGHT}" width="100%" role="img" aria-label={label}>
		{#each ticks as tick, position (position)}
			<line x1={AXIS} x2={width} y1={y(tick)} y2={y(tick)} class="ct-stats-grid" />
			<text x={AXIS - 6} y={y(tick) + 4} text-anchor="end" class="ct-stats-tick">{format(tick)}</text>
		{/each}
		{#each bars.labels as barLabel, index (index)}
			{@const x = AXIS + slot * index + (slot - barWidth) / 2}
			<g class="ct-stats-bar">
				<title>{describe(index)}</title>
				<rect x={AXIS + slot * index} y={TOP} width={slot} height={HEIGHT - BOTTOM - TOP} fill="transparent" />
				{#each bars.series as series, which (which)}
					{@const below = bars.series.slice(0, which).reduce((sum, other) => sum + (other.values[index] || 0), 0)}
					{@const value = series.values[index] || 0}
					{#if value > 0}
						<rect
							{x}
							y={y(below + value)}
							width={barWidth}
							height={Math.max(1, y(below) - y(below + value))}
							fill={series.color || 'var(--color-accent)'}
							rx="2"
						/>
					{/if}
				{/each}
				{#if counts && totals[index] > 0}
					<!-- "3 (17.6%)", the share under the count so narrow bars keep it legible. -->
					<text x={x + barWidth / 2} y={y(totals[index]) - 16} text-anchor="middle" class="ct-stats-count">
						<tspan>{format(totals[index])}</tspan>
						<tspan x={x + barWidth / 2} dy="11">({((totals[index] / sum) * 100).toFixed(1)}%)</tspan>
					</text>
				{/if}
				{#if index % step === 0}
					{#if slant}
						<text
							x={x + barWidth / 2}
							y={HEIGHT - BOTTOM + 12}
							text-anchor="end"
							transform="rotate(-40 {x + barWidth / 2} {HEIGHT - BOTTOM + 12})"
							class="ct-stats-tick"
						>
							{barLabel}
						</text>
					{:else}
						<text x={x + barWidth / 2} y={HEIGHT - 8} text-anchor="middle" class="ct-stats-tick">{barLabel}</text>
					{/if}
				{/if}
			</g>
		{/each}
	</svg>
	{#if bars.series.length > 1}
		<ul class="ct-stats-legend">
			{#each bars.series as series (series.media_type || series.label)}
				<li><span style:background-color={series.color}></span>{series.label}</li>
			{/each}
		</ul>
	{/if}
</div>
