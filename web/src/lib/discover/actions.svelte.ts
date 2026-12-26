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
 * the pages that show Discover cards. A card leaves at the press (`removed`)
 * and comes back if its action could not be saved; `onchange` is the page's own
 * reload, behind it.
 */
export class DiscoverActions {
	toast = $state<DiscoverToast | null>(null);
	readonly removed = new SvelteSet<string>();
	#timer: ReturnType<typeof setTimeout> | undefined;
	#page: () => { action_url: string; media_type: string; show_more?: boolean };
	#onchange: () => void;
	/** Actions are saved one after another: each corrects the saved rows the last one left. */
	#last: Promise<unknown> = Promise.resolve();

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

	#post(fields: Record<string, string>): Promise<{ message?: string; undo_token?: string } | null> {
		const answer = this.#last.then(() => this.#send(fields));
		this.#last = answer;
		return answer;
	}

	async #send(fields: Record<string, string>): Promise<{ message?: string; undo_token?: string } | null> {
		try {
			const response = await djangoForm(this.#page().action_url, fields, { json: true });
			if (!response.ok) throw new Error(String(response.status));
			return await response.json();
		} catch {
			this.show(dc.failed);
			return null;
		}
	}

	/** `key` is the title, which can show in several rows. */
	async act(action: 'planning' | 'dismiss', key: string, fields: DiscoverAction) {
		if (this.removed.has(key)) return;
		this.removed.add(key);
		const body = await this.#post(actionFields(action, fields));
		if (!body) {
			this.removed.delete(key);
			return;
		}
		this.show(body.message ?? '', body.undo_token, key);
		this.#onchange();
	}

	async undo(token: string, key?: string) {
		this.dismiss();
		if (key) this.removed.delete(key);
		const page = this.#page();
		const body = await this.#post({
			action: 'undo',
			undo_token: token,
			active_media_type: page.media_type,
			show_more: page.show_more ? '1' : '0',
			discover_debug: '0'
		});
		if (!body) {
			if (key) this.removed.add(key);
			return;
		}
		this.show(body.message ?? '');
		this.#onchange();
	}
}
