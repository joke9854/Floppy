import { mount } from 'svelte';

/**
 * Opening the track dialog (P4-D1). A Track button calls `openTrack`, which
 * mounts the dialog's host on the first tap: no page or layout carries the
 * dialog (bundle budget), only this module.
 */
export type TrackTarget = {
	mediaType: string;
	source: string;
	mediaId: string;
	season?: number | null;
	episode?: number | null;
	instanceId?: number | null;
};

export const trackRequest = $state<{
	target: TrackTarget | null;
	activity: TrackTarget | null;
	collection: TrackTarget | null;
	notice: string;
}>({
	target: null,
	activity: null,
	collection: null,
	notice: ''
});

let host: Promise<unknown> | null = null;

function mountHost(): void {
	host ??= import('./TrackHost.svelte').then(({ default: TrackHost }) => mount(TrackHost, { target: document.body }));
}

/**
 * Load the dialogs' code ahead of the first tap (a Track button's hover or
 * focus), so the dialog opens at once.
 */
export function preloadTrack(): void {
	mountHost();
	void import('./TrackDialog.svelte');
}

// Until the dialog's code has loaded, a dimmed page with a spinner says the
// tap was taken (plain DOM: the dialog's styles load with it).
let pending: HTMLElement | null = null;

function showPending(): void {
	if (pending || typeof document === 'undefined') return;
	pending = document.createElement('div');
	pending.className = 'ct-track-pending';
	pending.setAttribute('role', 'status');
	pending.setAttribute('aria-label', 'Loading…');
	pending.style.cssText = 'position:fixed;inset:0;z-index:50;display:grid;place-items:center;background:rgb(0 0 0/70%)';
	pending.innerHTML =
		'<span style="width:32px;height:32px;border-radius:50%;border:3px solid rgb(255 255 255/18%);' +
		'border-top-color:rgb(255 255 255/85%);animation:ct-spin .8s linear infinite"></span>' +
		'<style>@keyframes ct-spin{to{transform:rotate(360deg)}}</style>';
	document.body.append(pending);
}

/** The dialog is on screen: drop the loading veil. */
export function settlePending(): void {
	pending?.remove();
	pending = null;
}

export function openTrack(target: TrackTarget): void {
	trackRequest.notice = '';
	trackRequest.target = target;
	showPending();
	mountHost();
}

/** The Activity History dialog (P4-D7) from an episode row or a title's ⋯ menu. */
export function openActivity(target: TrackTarget): void {
	trackRequest.notice = '';
	trackRequest.activity = target;
	showPending();
	mountHost();
}

/** A title's collection dialog: its owned copies and Add Copy. */
export function openCollection(target: TrackTarget): void {
	trackRequest.notice = '';
	trackRequest.collection = target;
	showPending();
	mountHost();
}

let noticeTimer: ReturnType<typeof setTimeout> | undefined;

/** Say what happened, as the track dialog's toast does (a hero action's outcome). */
export function notify(message: string): void {
	if (!message) return;
	trackRequest.notice = message;
	mountHost();
	clearTimeout(noticeTimer);
	noticeTimer = setTimeout(() => (trackRequest.notice = ''), 4000);
}
