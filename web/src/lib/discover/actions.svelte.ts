import { SvelteSet } from 'svelte/reactivity';
import { djangoForm } from '#lib/csrf.ts';
import { dc } from './strings.ts';
import { actionFields, type DiscoverAction } from './types.ts';

export interface DiscoverToast {
	message: string;
	undo?: string;
	key?: string;
}

/**
 * Add to Planning and Hide from Discover, with their toast and its Undo, for
 * the pages that show Discover cards. A card leaves as soon as its action is
 * saved (`removed`); `onchange` is the page's own reload, behind it.
 */
export class DiscoverActions {
	busy = $state('');
	toast = $state<DiscoverToast | null>(null);
	readonly removed = new SvelteSet<string>();
	#timer: ReturnType<typeof setTimeout> | undefined;
	#page: () => { action_url: string; media_type: string; show_more?: boolean };
	#onchange: () => void;

	constructor(page: () => { action_url: string; media_type: string; show_more?: boolean }, onchange = () => {}) {
		this.#page = page;
		this.#onchange = onchange;
	}

	show(message: string, undo?: string, key?: string) {
		clearTimeout(this.#timer);
		this.toast = { message, undo, key };
		this.#timer = setTimeout(() => this.dismiss(), 8000);
	}

	dismiss() {
		clearTimeout(this.#timer);
		this.toast = null;
	}

	async #post(fields: Record<string, string>): Promise<{ message?: string; undo_token?: string } | null> {
		try {
			const response = await djangoForm(this.#page().action_url, fields, { json: true });
			if (!response.ok) throw new Error(String(response.status));
			return await response.json();
		} catch {
			this.show(dc.failed);
			return null;
		}
	}

	/** `busyKey` marks the pressed card; `key` is the title, which can show in several rows. */
	async act(action: 'planning' | 'dismiss', busyKey: string, key: string, fields: DiscoverAction) {
		if (this.busy) return;
		this.busy = busyKey;
		const body = await this.#post(actionFields(action, fields));
		this.busy = '';
		if (!body) return;
		this.removed.add(key);
		this.show(body.message ?? '', body.undo_token, key);
		this.#onchange();
	}

	async undo(token: string, key?: string) {
		this.dismiss();
		const page = this.#page();
		const body = await this.#post({
			action: 'undo',
			undo_token: token,
			active_media_type: page.media_type,
			show_more: page.show_more ? '1' : '0',
			discover_debug: '0'
		});
		if (!body) return;
		if (key) this.removed.delete(key);
		this.show(body.message ?? '');
		this.#onchange();
	}
}
