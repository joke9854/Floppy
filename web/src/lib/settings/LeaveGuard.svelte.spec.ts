import { page } from 'vitest/browser';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';

type Navigation = {
	type: string;
	to: { url: URL } | null;
	willUnload: boolean;
	delta?: number;
	cancel: () => void;
};
const { hooks, goto } = vi.hoisted(() => ({
	hooks: { before: null as ((navigation: unknown) => void) | null },
	goto: vi.fn()
}));
vi.mock('$app/navigation', () => ({
	beforeNavigate: (hook: (navigation: unknown) => void) => (hooks.before = hook),
	afterNavigate: vi.fn(),
	goto
}));

import LeaveGuard from './LeaveGuard.svelte';
import { trackEdits } from './unsaved.svelte.ts';

const go = (over: Partial<Navigation> = {}) => {
	const navigation = {
		type: 'link',
		to: { url: new URL('http://localhost/settings/rss') },
		willUnload: false,
		cancel: vi.fn(),
		...over
	};
	hooks.before!(navigation);
	return navigation;
};

describe('LeaveGuard', () => {
	let form: { value: string; edits: ReturnType<typeof trackEdits> };
	let stop: () => void;

	beforeEach(async () => {
		goto.mockClear();
		await render(LeaveGuard);
		form = { value: 'a' } as typeof form;
		stop?.();
		stop = $effect.root(() => {
			form.edits = trackEdits(() => form.value);
		});
		await vi.waitFor(() => expect(form.edits.dirty).toBe(false));
	});

	it('lets a page without changes go', async () => {
		expect(go().cancel).not.toHaveBeenCalled();
	});

	it('asks before changes are lost, and stays or goes as told', async () => {
		form.value = 'b';
		expect(go().cancel).toHaveBeenCalled();
		await expect.element(page.getByRole('dialog', { name: 'Leave without saving?' })).toBeVisible();
		await page.getByRole('button', { name: 'Keep editing' }).click();
		expect(goto).not.toHaveBeenCalled();

		go();
		await page.getByRole('button', { name: 'Discard changes' }).click();
		expect(goto).toHaveBeenCalledOnce();
	});

	it('leaves closing the tab to the browser', async () => {
		form.value = 'b';
		expect(go({ type: 'leave', to: null }).cancel).toHaveBeenCalled();
		await expect.element(page.getByRole('dialog')).not.toBeInTheDocument();
	});

	it('is quiet once saved, but not about edits made while saving', async () => {
		form.value = 'b';
		const sent = form.edits.sending();
		form.value = 'c';
		sent();
		expect(form.edits.dirty).toBe(true);
		form.edits.sending()();
		expect(go().cancel).not.toHaveBeenCalled();
	});
});
