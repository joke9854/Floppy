/**
 * The shell's search palette (P4-M2): Ctrl/Cmd+K, `/`, the sidebar's Search
 * button and Discover's search button open it. The shell loads the palette
 * on the first open, so no page carries it (bundle budget).
 */
import type { Component } from 'svelte';

export const palette = $state<{ open: boolean; Palette: Component | null }>({
	open: false,
	Palette: null
});

export function openPalette(): void {
	palette.open = true;
	if (palette.Palette) return;
	import('./Palette.svelte').then(
		(module) => {
			palette.Palette = module.default;
		},
		// Offline or a stale deploy: let the next try load it again.
		() => (palette.open = false)
	);
}

function typing(target: EventTarget | null): boolean {
	return (
		target instanceof HTMLElement &&
		(target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))
	);
}

/**
 * The shell's keys, as the Django shell's: Ctrl/Cmd+K anywhere, `/` when not
 * typing. Neither opens a second dialog over one already open.
 */
export function paletteShortcut(event: KeyboardEvent): void {
	if (event.defaultPrevented) return;
	const key = event.key.toLowerCase();
	const ctrlK = (event.ctrlKey || event.metaKey) && !event.altKey && key === 'k';
	// Ctrl/Cmd+K is the shell's, as on Django: never the browser's search bar.
	if (ctrlK) event.preventDefault();
	const slash =
		key === '/' && !event.ctrlKey && !event.metaKey && !event.altKey && !typing(event.target);
	if (!ctrlK && !slash) return;
	if (palette.open || document.querySelector('[role="dialog"]')) return;
	event.preventDefault();
	openPalette();
}
