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
		// Centred on the art (200px tall, under the row's 12px for the hover lift), not on the whole row.
		const arrow = document.querySelector<HTMLElement>('.ct-row-wrap')!;
		expect(arrow.style.getPropertyValue('--ct-row-art-middle')).toBe('112px');
	});

	it('does not follow the mouse once the button is up (a menu took the release)', async () => {
		render(RowHost);
		const row = document.querySelector<HTMLElement>('.ct-row')!;
		const pointer = (type: string, clientX: number, buttons: number) =>
			row.dispatchEvent(
				new PointerEvent(type, { bubbles: true, pointerId: 1, pointerType: 'mouse', button: 0, buttons, clientX })
			);

		pointer('pointerdown', 200, 1);
		// No pointerup reached the row; the mouse now moves with no button held.
		pointer('pointermove', 100, 0);
		pointer('pointermove', 50, 0);

		expect(row.scrollLeft).toBe(0);
		expect(row.classList.contains('is-dragging')).toBe(false);
	});

	it('still drags with the button held', async () => {
		render(RowHost);
		const row = document.querySelector<HTMLElement>('.ct-row')!;
		const pointer = (type: string, clientX: number, buttons: number) =>
			row.dispatchEvent(
				new PointerEvent(type, { bubbles: true, pointerId: 1, pointerType: 'mouse', button: 0, buttons, clientX })
			);

		pointer('pointerdown', 200, 1);
		pointer('pointermove', 100, 1);

		expect(row.scrollLeft).toBe(100);
		pointer('pointerup', 100, 0);
	});
});
