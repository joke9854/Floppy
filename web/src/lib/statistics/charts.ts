import type { components } from '#lib/api/client.ts';
import type { Bars } from './types.ts';

type Chart = components['schemas']['StatisticsScreenChart'];
type Consumption = components['schemas']['StatisticsScreenConsumption'];

/** The page's slug-to-label map (statistics-charts.js MEDIA_SLUG_TO_LABEL). */
export const SLUG_LABEL: Record<string, string> = {
	tv: 'TV Show',
	movie: 'Movie',
	anime: 'Anime',
	music: 'Music',
	podcast: 'Podcast',
	book: 'Book',
	comic: 'Comic',
	boardgame: 'Board Game',
	game: 'Game',
	manga: 'Manga'
};

/** Top Genres colours, in order (GENRE_PALETTE). */
export const GENRE_PALETTE = [
	'#6366f1',
	'#ec4899',
	'#10b981',
	'#f59e0b',
	'#3b82f6',
	'#8b5cf6',
	'#ef4444',
	'#14b8a6',
	'#f97316',
	'#a855f7',
	'#06b6d4',
	'#84cc16'
];

/** Each type's colour (date-range.js MEDIA_TYPE_VISUALS). */
export const TYPE_COLOR: Record<string, string> = {
	tv: '#10b981',
	movie: '#f97316',
	anime: '#3b82f6',
	manga: '#ef4444',
	game: '#eab308',
	boardgame: '#84cc16',
	book: '#d946ef',
	comic: '#06b6d4',
	music: '#fb7185',
	podcast: '#a855f7'
};

export const GENRE_TYPES = new Set(['tv', 'movie', 'anime', 'music', 'game']);

export interface Scale {
	max: number;
	ticks: number[];
}

/**
 * A value axis whose steps are 1, 2 or 5 × 10ⁿ and whose top is the first
 * step at or above the data (about six steps), as Chart.js picks them.
 * `integer` keeps counts whole: no 0.5 items.
 */
export function niceScale(top: number, integer = false): Scale {
	const value = Math.max(0, top);
	if (value === 0) return { max: 1, ticks: [0, 1] };
	const rough = value / 6;
	const power = 10 ** Math.floor(Math.log10(rough));
	let step = [1, 2, 5, 10].map((factor) => factor * power).find((candidate) => candidate >= rough) ?? 10 * power;
	if (integer) step = Math.max(1, Math.round(step));
	const max = Math.ceil(value / step - 1e-9) * step;
	const ticks: number[] = [];
	for (let tick = 0; tick <= max + step / 2; tick += step) ticks.push(+tick.toFixed(6));
	return { max, ticks };
}

/** Hours as the page's durations: "46h 57min", or "1d 22h 57min" in long units (stats_utils). */
export function durationLabel(hours: number, format = 'hours_minutes'): string {
	const total = Math.max(0, Math.round(hours * 60));
	if (total === 0) return '0h 0min';
	if (format !== 'long_units') return `${Math.floor(total / 60)}h ${total % 60}min`;
	if (total < 60) return `${total}min`;
	if (total < 1440) return `${Math.floor(total / 60)}h ${total % 60}min`;
	const months = Math.floor(total / 43800);
	const days = Math.floor((total % 43800) / 1440);
	const hoursLeft = Math.floor((total % 1440) / 60);
	const minutes = total % 60;
	const parts = [months && `${months}mo`, days && `${days}d`, hoursLeft && `${hoursLeft}h`].filter(Boolean);
	if (minutes || !parts.length) parts.push(`${minutes}min`);
	return parts.join(' ');
}

/** Activity Rhythm's dot size and colour per tier (drawRhythmChart). */
export const RHYTHM_TIERS = 6;
export const RHYTHM_CELL = 12;
export const rhythmRadius = (tier: number) => (tier === 0 ? 1.5 : 2 + (tier / RHYTHM_TIERS) * (RHYTHM_CELL / 2 - 2));
export const rhythmFill = (tier: number) =>
	tier === 0 ? 'rgba(255,255,255,0.05)' : `rgba(99,102,241,${(0.2 + 0.8 * (tier / RHYTHM_TIERS)).toFixed(2)})`;

/** Activity Rhythm's six tiers by quantile of the non-zero cells (drawRhythmChart). */
export function rhythmTiers(matrix: number[][], tiers = 6): number[][] {
	const values = matrix
		.flat()
		.filter((value) => value > 0)
		.sort((a, b) => a - b);
	const tierFor = (value: number) => {
		if (value <= 0 || !values.length) return 0;
		let low = 0;
		let high = values.length;
		while (low < high) {
			const middle = (low + high) >> 1;
			if (values[middle] < value) low = middle + 1;
			else high = middle;
		}
		return Math.min(tiers, Math.floor((low / values.length) * tiers) + 1);
	};
	return matrix.map((row) => row.map(tierFor));
}

export interface Slice {
	label: string;
	value: number;
	color: string;
}

/**
 * Status Composition: every type's count per status, or the picked type's
 * column (empty statuses dropped), as the page draws it.
 */
export function statusSlices(status: Chart, mediaType: string): Slice[] {
	if (mediaType === 'all') {
		return status.series
			.map((series) => ({ label: series.label, value: series.values.reduce((a, b) => a + b, 0), color: series.color }))
			.filter((slice) => slice.value > 0);
	}
	const column = status.labels.indexOf(SLUG_LABEL[mediaType] ?? '');
	if (column < 0) return [];
	return status.series
		.map((series) => ({ label: series.label, value: series.values[column] || 0, color: series.color }))
		.filter((slice) => slice.value > 0);
}

/** Rating Distribution: items per score, every type or the picked one. */
export function ratingBars(ratings: Chart, mediaType: string): { bars: Bars; total: number } {
	const series =
		mediaType === 'all' ? ratings.series : ratings.series.filter((entry) => entry.label === SLUG_LABEL[mediaType]);
	const values = ratings.labels.map((_, index) => series.reduce((sum, entry) => sum + (entry.values[index] || 0), 0));
	return {
		bars: { labels: ratings.labels, series: [{ label: 'Items', media_type: '', color: '#6366f1', values }] },
		total: values.reduce((a, b) => a + b, 0)
	};
}

/** A combined hours chart for the type (the page falls back to nothing). */
export function combinedBars(charts: Record<string, Chart>, mediaType: string): Bars | null {
	const chart = charts[mediaType];
	if (!chart || !chart.labels.length || !chart.series.some((entry) => entry.values.some((value) => value > 0)))
		return null;
	return chart;
}

export interface Tile {
	label: string;
	value: string;
	caption: string;
	bonus: boolean;
	/** The page's icon: clock, gamepad, book-open, repeat or checkmark. */
	icon: string;
}

const fmt = (value: number, decimals: number) =>
	value.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });

/** The consumption tiles (date-range.js consumptionTiles). */
export function consumptionTiles(consumption: Consumption | undefined): Tile[] {
	if (!consumption?.has_data || !consumption.primary) return [];
	const { primary, secondary } = consumption;
	const unit = primary.unit === 'Hours' ? 'hrs' : primary.unit;
	const buckets = [
		['Per Year', 'per_year'],
		['Per Month', 'per_month'],
		['Per Day', 'per_day']
	] as const;
	const tiles: Tile[] = buckets.map(([label, field]) => ({
		label,
		value: `${fmt(primary[field], 1)} ${unit}`,
		caption: secondary ? `${fmt(secondary[field], 1)} ${secondary.unit}` : '',
		bonus: false,
		icon: primary.icon || 'clock'
	}));
	for (const bonus of consumption.bonuses) {
		if (bonus.kind === 'playtime') {
			tiles.push({
				label: 'Average Playtime',
				value: bonus.value < 1 ? `${Math.round(bonus.value * 60)} min` : `${fmt(bonus.value, 1)} hrs`,
				caption: 'Per Day',
				bonus: true,
				icon: 'gamepad'
			});
		} else if (bonus.kind === 'length') {
			tiles.push({
				label: 'Average Length',
				value: fmt(bonus.value, 0),
				caption: 'Pages',
				bonus: true,
				icon: 'book-open'
			});
		} else {
			tiles.push({
				label: bonus.label,
				value: `${fmt(bonus.value, 2)} ${bonus.unit}`,
				caption: '',
				bonus: true,
				icon: bonus.icon
			});
		}
	}
	return tiles;
}
