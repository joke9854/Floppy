<script lang="ts">
	import Award from '@lucide/svelte/icons/award';
	import Calendar from '@lucide/svelte/icons/calendar';
	import Bars from '@lucide/svelte/icons/chart-no-axes-column-increasing';
	import CircleCheck from '@lucide/svelte/icons/circle-check-big';
	import Flame from '@lucide/svelte/icons/flame';
	import type { components } from '#lib/api/client.ts';
	import Hint from '#lib/ui/Hint.svelte';
	import { st } from './strings.ts';

	type Summary = components['schemas']['StatisticsScreenSummary'];

	/**
	 * The summary cards (statistics.html): Completed Items, Average Rating,
	 * Most Active Day, Current Streak for the picked type, and Activity
	 * against the compared period (every type, as on the page).
	 */
	let {
		summary,
		activity,
		scaleMax
	}: {
		summary: Summary | null;
		activity: components['schemas']['StatisticsScreenActivity'];
		scaleMax: number;
	} = $props();
</script>

<div class="ct-stat-cards">
	<div class="ct-stat-card">
		<span class="ct-stat-card__icon is-blue"><CircleCheck class="size-5" aria-hidden="true" /></span>
		<div>
			<h3>{st.completed}</h3>
			{#if summary?.total}
				<p class="ct-stat-card__value">{summary.completed} <small>/ {summary.total}</small></p>
			{:else}<p class="ct-stat-card__value is-empty">--</p>{/if}
		</div>
	</div>
	<div class="ct-stat-card">
		<span class="ct-stat-card__icon is-gold"><Award class="size-5" aria-hidden="true" /></span>
		<div>
			<h3>{st.averageRating}</h3>
			{#if summary?.has_score}
				<p class="ct-stat-card__value">{summary.average_score} <small>/ {scaleMax}</small></p>
			{:else}<p class="ct-stat-card__value is-empty">--</p>{/if}
		</div>
	</div>
	<div class="ct-stat-card">
		<span class="ct-stat-card__icon is-green"><Calendar class="size-5" aria-hidden="true" /></span>
		<div>
			<h3>{st.mostActiveDay}</h3>
			{#if summary?.most_active_day}
				<p class="ct-stat-card__value">{summary.most_active_day}</p>
				<p class="ct-stat-card__sub">{st.ofActivity(summary.most_active_day_percentage)}</p>
			{:else}<p class="ct-stat-card__value is-empty">--</p>{/if}
		</div>
	</div>
	<div class="ct-stat-card">
		<span class="ct-stat-card__icon is-red"><Flame class="size-5" aria-hidden="true" /></span>
		<div>
			<h3>{st.currentStreak}</h3>
			{#if summary?.most_active_day}
				<p class="ct-stat-card__value">{st.days(summary.current_streak)}</p>
				<p class="ct-stat-card__sub">
					{st.longest(summary.longest_streak)}
					{#if summary.longest_streak_dates}<Hint text={summary.longest_streak_dates} />{/if}
				</p>
			{:else}<p class="ct-stat-card__value is-empty">--</p>{/if}
		</div>
	</div>
	<div class="ct-stat-card">
		<span class={['ct-stat-card__icon', `is-${activity.state}`]}><Bars class="size-5" aria-hidden="true" /></span>
		<div>
			<h3>{st.activity}</h3>
			<p class={['ct-stat-card__value', `is-${activity.state}`, !activity.badge && 'is-empty']}>
				{activity.badge || '--'}
			</p>
			{#if activity.badge}
				<p class="ct-stat-card__sub">
					{st.vs(activity.period_label)}
					{#if activity.tooltip}
						<Hint
							text={`${activity.tooltip.current_label}: ${activity.tooltip.current_total}\n${activity.tooltip.comparison_label}: ${activity.tooltip.comparison_total}`}
						/>
					{/if}
				</p>
			{/if}
		</div>
	</div>
</div>
