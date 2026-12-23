import { page } from 'vitest/browser';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { render } from 'vitest-browser-svelte';
import './settings.css';
import SaveBar from './SaveBar.svelte';

const label = 'Save appearance';
const save = page.getByRole('button', { name: label });

describe('SaveBar', () => {
	beforeEach(() => vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] }));
	afterEach(() => vi.useRealTimers());

	it('is hidden until something changes, and again when the change is undone', async () => {
		const bar = await render(SaveBar, { dirty: false, label });
		expect(save.query()).toBeNull();
		await bar.rerender({ dirty: true });
		await expect.element(save).toBeEnabled();
		await expect.element(page.getByRole('status')).toHaveTextContent('Unsaved changes');
		await bar.rerender({ dirty: false });
		await vi.waitFor(() => expect(save.query()).toBeNull());
		expect(page.getByRole('status').element().textContent).toBe('');
	});

	it('says it was saved, then goes away', async () => {
		const bar = await render(SaveBar, { dirty: true, label });
		await bar.rerender({ dirty: false, status: 'Appearance saved.' });
		await expect.element(page.getByRole('status')).toHaveTextContent('Appearance saved.');
		await expect.element(save).toBeDisabled();
		vi.advanceTimersByTime(3000);
		await vi.waitFor(() => expect(save.query()).toBeNull());
	});

	it('stays with the reason when saving fails', async () => {
		const bar = await render(SaveBar, { dirty: true, label });
		await bar.rerender({ dirty: true, status: 'Could not save.', failed: true });
		await expect.element(page.getByRole('status')).toHaveTextContent('Could not save.');
		vi.advanceTimersByTime(3000);
		await expect.element(save).toBeEnabled();
	});
});
