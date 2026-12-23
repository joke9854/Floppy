<script lang="ts">
	import { page } from '$app/state';
	import { STATUS_LOOKS, type StatusIconStyle } from '#lib/media/status.ts';

	/**
	 * A title's status on its poster's border, in the style chosen in
	 * Appearance: a small dark pill or a colour tab on the bottom edge, an icon
	 * on a line, or a colour tab over the top edge.
	 *
	 * The progress shows only while the card is hovered or has keyboard focus:
	 * the mark (and the line) fills up to it. A touch screen has no hover, so
	 * there it stays filled.
	 *
	 * It goes right after the poster's frame, inside the card's link, and is
	 * rendered without a status too: it keeps the same room under every poster
	 * of a row, so their titles line up.
	 */
	let {
		status,
		progress = null,
		look
	}: {
		status: string | null | undefined;
		progress?: { percent: number; paused: boolean } | null;
		/** Appearance's previews name their style; a card takes the account's. */
		look?: StatusIconStyle;
	} = $props();

	const style = $derived<StatusIconStyle>(look ?? page.data?.statusIcon ?? 'pill');
	const state = $derived(STATUS_LOOKS[status ?? '']);
	const lined = $derived(style === 'line' && (look !== undefined || page.data?.progressBar !== false));
	// Null when the card doesn't know: an empty line would say nothing is watched.
	const percent = $derived(status === 'Completed' ? 100 : status === 'Planning' ? 0 : (progress?.percent ?? null));
	const label = $derived(progress ? `${status}, ${progress.percent}%` : status);
</script>

<span class="ct-status" data-look={style} data-status={state?.slug}>
	{#if state}
		{#if lined && percent !== null}
			<span class="ct-status__line" aria-hidden="true"><i style:--ct-fill="{percent}%"></i></span>
		{/if}
		<span class={['ct-status__mark', progress && 'has-fill']} title={label}>
			{@render face()}
			{#if progress}
				<span class="ct-status__fill" style:--ct-fill="{progress.percent}%" aria-hidden="true">{@render face()}</span>
			{/if}
			<span class="sr-only">{label}</span>
		</span>
	{/if}
</span>

{#snippet face()}
	{#if style === 'tab'}
		<svg class="ct-status__tab" viewBox="0 0 68 24" aria-hidden="true">
			<path d="M0 24C9 24 11 19 13 12S18 0 26 0H42C50 0 53 5 55 12S59 24 68 24z" />
		</svg>
	{/if}
	{#if state}
		<svg class={['ct-status__icon', state.stroked && 'is-stroked']} viewBox="0 0 24 24" aria-hidden="true">
			<path d={state.path} />
		</svg>
	{/if}
{/snippet}

<style>
	/* A strip right under the poster: its top edge is the poster's bottom edge. */
	.ct-status {
		/* 1 while the progress shows. */
		--ct-shown: 0;

		position: relative;
		z-index: 1;
		display: block;
		height: 0;
	}

	:global(
			:is(
				a:hover,
				a:focus-visible,
				.ct-library-card:hover,
				.ct-library-card:has(:focus-visible),
				.ct-settings-option:hover,
				.ct-settings-option:has(:focus-visible)
			)
		)
		.ct-status {
		--ct-shown: 1;
	}

	@media (hover: none) {
		.ct-status {
			--ct-shown: 1;
		}
	}

	/* The pill and the line's icon hang below the poster. */
	.ct-status:is([data-look='pill'], [data-look='line']) {
		height: 10px;
	}

	.ct-status[data-status='completed'] {
		--ct-status: #56d492;
	}

	.ct-status[data-status='in-progress'] {
		--ct-status: var(--color-accent);
	}

	.ct-status[data-status='planning'] {
		--ct-status: #ffc75d;
	}

	.ct-status[data-status='paused'] {
		--ct-status: #ff9a5a;
	}

	.ct-status[data-status='dropped'] {
		--ct-status: #ff7d73;
	}

	.ct-status__mark {
		position: absolute;
		display: grid;
		place-items: center;
		color: var(--ct-status);
	}

	.ct-status__icon {
		width: 14px;
		height: 14px;
		fill: currentColor;
	}

	.ct-status__icon.is-stroked {
		fill: none;
		stroke: currentColor;
		stroke-linecap: round;
		stroke-linejoin: round;
		stroke-width: 4;
	}

	/* The mark again in its colour, over a dark one, cut at the progress. A few
	   percent still show inside the round corners. */
	.ct-status__fill {
		position: absolute;
		inset: 0;
		display: grid;
		place-items: center;
		border-radius: inherit;
		background-color: var(--ct-status);
		clip-path: inset(0 calc(100% - max(14%, var(--ct-fill)) * var(--ct-shown)) 0 0);
		color: var(--color-page-bg);
		transition: clip-path var(--motion-progress) var(--ease-standard);
	}

	/* The colour tabs go dark for their fill to show. */
	.has-fill {
		--ct-status-base: color-mix(in srgb, #2b2a33 calc(var(--ct-shown) * 100%), var(--ct-status));
		--ct-status-ink: color-mix(in srgb, var(--ct-status) calc(var(--ct-shown) * 100%), var(--color-page-bg));
	}

	/* Pill: the detail page's Watched pill (.ct-poster-watched), without its words. */
	[data-look='pill'] .ct-status__mark {
		top: -12px;
		left: calc(50% - 21px);
		width: 42px;
		height: 24px;
		border-radius: 999px;
		background-color: rgb(12 12 16 / 72%);
		backdrop-filter: blur(10px);
	}

	/* Tab: colour growing out of the bottom edge. */
	[data-look='tab'] .ct-status__mark {
		bottom: 0;
		left: calc(50% - 34px);
		width: 68px;
		height: 24px;
	}

	.ct-status__tab {
		position: absolute;
		inset: 0;
		fill: var(--ct-status-base, var(--ct-status));
		transition: fill var(--motion-short) var(--ease-standard);
	}

	[data-look='tab'] .ct-status__icon {
		position: relative;
		top: 1px;
		color: var(--ct-status-ink, var(--color-page-bg));
		transition: color var(--motion-short) var(--ease-standard);
	}

	/* The tab's flared feet hide a small share: the fill starts past them. */
	[data-look='tab'] .ct-status__fill {
		background: none;
		clip-path: inset(0 calc(100% - (16% + 0.84 * var(--ct-fill)) * var(--ct-shown)) 0 0);
	}

	.ct-status__fill .ct-status__tab {
		fill: var(--ct-status);
	}

	.ct-status__fill .ct-status__icon {
		color: var(--color-page-bg);
	}

	/* Line: the icon in a notch cut out of the poster, on a line that comes and
	   fills up with the progress. */
	[data-look='line'] .ct-status__mark {
		top: -14px;
		left: calc(50% - 14px);
		width: 28px;
		height: 28px;
		border-radius: 999px;
		background-color: var(--color-surface-muted);
		box-shadow: inset 0 0 0 1px rgb(255 255 255 / 12%);
	}

	/* As tall as the poster's corners, to follow their curve. */
	.ct-status__line {
		position: absolute;
		right: 0;
		bottom: 100%;
		left: 0;
		display: flex;
		align-items: flex-end;
		height: 20px;
		overflow: hidden;
		border-radius: 0 0 var(--ct-status-radius, var(--radius-ct-sm)) var(--ct-status-radius, var(--radius-ct-sm));
		background: linear-gradient(rgb(20 19 26 / 72%) 0 0) bottom / 100% 5px no-repeat;
		opacity: var(--ct-shown);
	}

	.ct-status__line i {
		width: 100%;
		height: 5px;
		background-color: var(--ct-status);
		clip-path: inset(0 calc(100% - var(--ct-fill) * var(--ct-shown)) 0 0);
		transition: clip-path var(--motion-progress) var(--ease-standard);
	}

	.ct-status__line,
	:global(:is(.ct-poster-frame, .ct-library-poster, .ct-search-card__art, .ct-status-demo)):has(
		+ .ct-status[data-look='line'][data-status]
	) {
		mask-image: radial-gradient(circle at 50% 100%, transparent 17.5px, #000 18.2px);
	}

	/* The notch cuts off a ring drawn around the poster: this one is inside. */
	:global(:is(a, button):focus-visible > :is(.ct-poster-frame, .ct-library-poster, .ct-search-card__art)):has(
		+ .ct-status[data-look='line'][data-status]
	) {
		outline: 2px solid var(--color-accent);
		outline-offset: -2px;
	}

	/* Top tab: colour over the top edge, placed on the card. */
	.ct-status[data-look='top_tab'] {
		position: static;
	}

	[data-look='top_tab'] .ct-status__mark {
		z-index: 1;
		top: -7px;
		left: 14px;
		width: 28px;
		height: 32px;
		border-radius: 6px 6px 9px 9px;
		background-color: var(--ct-status-base, var(--ct-status));
		box-shadow: 0 3px 8px rgb(0 0 0 / 35%);
		color: var(--ct-status-ink, var(--color-page-bg));
	}

	/* It follows the poster's 3px lift. */
	.ct-status__mark,
	.ct-status__line {
		transition:
			translate var(--motion-short) var(--ease-standard),
			opacity var(--motion-short) var(--ease-standard),
			background-color var(--motion-short) var(--ease-standard),
			color var(--motion-short) var(--ease-standard);
	}

	:global(:is(.ct-poster-link:hover, .ct-library-card:not(.is-selecting):hover))
		:is(.ct-status__mark, .ct-status__line) {
		translate: 0 -3px;
	}
</style>
