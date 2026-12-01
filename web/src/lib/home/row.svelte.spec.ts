import { page } from 'vitest/browser';
import { describe, expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import RowHost from './RowHost.test.svelte';

describe('Row arrows', () => {
	it('shows only the arrows that have more cards that way, and pages the row', async () => {
		render(RowHost);
		const back = page.getByRole('button', { name: 'Scroll back' });
		const forward = page.getByRole('button', { name: 'Scroll forward' });
		const row = document.querySelector<HTMLElement>('.ct-row')!;

		await expect.element(forward).toBeVisible();
		// Hidden: out of the accessibility tree too.
		await expect.element(back).not.toBeInTheDocument();
		await forward.click();

		await expect.poll(() => row.scrollLeft).toBeGreaterThan(0);
		await expect.element(back).toBeVisible();
		// Centred on the art (200px tall), not on the whole row.
		const arrow = document.querySelector<HTMLElement>('.ct-row-wrap')!;
		expect(arrow.style.getPropertyValue('--ct-row-art-middle')).toBe('100px');
	});
});
