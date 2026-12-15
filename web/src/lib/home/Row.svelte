<script lang="ts">
	import type { Snippet } from 'svelte';
	import ChevronLeft from '@lucide/svelte/icons/chevron-left';
	import ChevronRight from '@lucide/svelte/icons/chevron-right';
	import { t } from '#lib/strings.ts';

	/**
	 * A horizontal row of cards. Touch and trackpads scroll it natively, a
	 * mouse drags it (a drag never opens the card under the pointer), once
	 * focused the arrow keys scroll it, and with a mouse the arrow buttons at
	 * its ends page through it (shown only while there is more that way).
	 */
	let {
		labelledby,
		label,
		progress = false,
		rowClass = 'ct-row',
		role = 'region',
		art = '.ct-progress-frame, .ct-poster-frame',
		scroller = $bindable(),
		children
	}: {
		labelledby?: string;
		/** The row's name, where its heading has no id. */
		label?: string;
		progress?: boolean;
		/** The scroller's own class: a detail page's rails keep theirs (ct-detail-rail, ct-ep-strip). */
		rowClass?: string;
		role?: 'region' | 'tabpanel';
		/** The cards' art, whose middle the arrows sit on. */
		art?: string;
		/** The scroller, for a page that scrolls it itself (the episode strip's current episode). */
		scroller?: HTMLDivElement;
		children: Snippet;
	} = $props();

	let row: HTMLDivElement;
	$effect(() => {
		scroller = row;
	});
	let dragging = $state(false);
	let start: { x: number; scroll: number; id: number } | null = null;
	let canBack = $state(false);
	let canForward = $state(false);
	// The arrows sit on the middle of the cards' art, not of art and titles.
	let artMiddle = $state<number | null>(null);

	function measure() {
		// A smooth scroll can still fire once the row is gone.
		if (!row) return;
		// A snapping rail rests on its own 4px padding, not on 0.
		canBack = row.scrollLeft > 8;
		canForward = row.scrollLeft + row.clientWidth < row.scrollWidth - 1;
		const frame = row.querySelector(art)?.getBoundingClientRect();
		if (frame?.height) artMiddle = Math.round(frame.top - row.getBoundingClientRect().top + frame.height / 2);
	}

	$effect(() => {
		measure();
		const observer = new ResizeObserver(measure);
		observer.observe(row);
		for (const card of row.children) observer.observe(card);
		return () => observer.disconnect();
	});

	function page(direction: 1 | -1) {
		const smooth = !matchMedia('(prefers-reduced-motion: reduce)').matches;
		row.scrollBy({ left: direction * row.clientWidth * 0.8, behavior: smooth ? 'smooth' : 'auto' });
	}

	function down(event: PointerEvent) {
		if (event.pointerType !== 'mouse' || event.button !== 0) return;
		// A press on a card's button (check, status menu, lists) is not a drag.
		if (event.target instanceof Element && event.target.closest('button')) return;
		start = { x: event.clientX, scroll: row.scrollLeft, id: event.pointerId };
	}

	function move(event: PointerEvent) {
		if (!start || event.pointerId !== start.id) return;
		// The release went elsewhere (a menu opened over the page took it):
		// with no button held this is not a drag, so stop following the mouse.
		if ((event.buttons & 1) === 0) return up(event);
		const dx = event.clientX - start.x;
		if (!dragging) {
			if (Math.abs(dx) < 6) return;
			// Capture only once it is a drag: capturing on press would send
			// every click to the row instead of the card's link or check.
			dragging = true;
			row.setPointerCapture(event.pointerId);
		}
		row.scrollLeft = start.scroll - dx;
	}

	function up(event: PointerEvent) {
		if (!start || event.pointerId !== start.id) return;
		start = null;
		if (row.hasPointerCapture(event.pointerId)) row.releasePointerCapture(event.pointerId);
		// Let the click that ends a drag land on nothing.
		if (dragging) requestAnimationFrame(() => (dragging = false));
	}
</script>

<div class="ct-row-wrap" style:--ct-row-art-middle={artMiddle === null ? null : `${artMiddle}px`}>
	<!-- A scrollable region takes focus so keyboards can scroll it (WCAG 2.1.1). -->
	<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
	<div
		bind:this={row}
		class={[rowClass, progress && 'has-progress', dragging && 'is-dragging']}
		{role}
		aria-labelledby={labelledby}
		aria-label={label}
		tabindex="0"
		onpointerdown={down}
		onpointermove={move}
		onpointerup={up}
		onpointercancel={up}
		onscroll={measure}
	>
		{@render children()}
	</div>
	<!-- Mouse only: the row itself takes the keyboard, so these skip the tab order. -->
	<button
		type="button"
		class="ct-row-arrow is-back"
		tabindex="-1"
		aria-label={t.scrollBack}
		hidden={!canBack}
		onclick={() => page(-1)}
	>
		<ChevronLeft class="size-5" aria-hidden="true" />
	</button>
	<button
		type="button"
		class="ct-row-arrow is-forward"
		tabindex="-1"
		aria-label={t.scrollForward}
		hidden={!canForward}
		onclick={() => page(1)}
	>
		<ChevronRight class="size-5" aria-hidden="true" />
	</button>
</div>
