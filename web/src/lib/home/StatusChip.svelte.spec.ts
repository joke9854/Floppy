import { describe, expect, it } from 'vitest';
import { userEvent } from 'vitest/browser';
import { render } from 'vitest-browser-svelte';
import { STATUS_LOOKS } from '#lib/media/status.ts';
import StatusChip from './StatusChip.svelte';

const line = () => document.querySelector<HTMLElement>('.ct-status__line i')?.style.getPropertyValue('--ct-fill');

describe('StatusChip', () => {
	it.each(Object.entries(STATUS_LOOKS))('names and colours %s', (status, look) => {
		render(StatusChip, { status });

		expect(document.querySelector('.ct-status')?.getAttribute('data-status')).toBe(look.slug);
		expect(document.querySelector('.ct-status__mark')?.getAttribute('title')).toBe(status);
		expect(document.querySelector('.sr-only')?.textContent).toBe(status);
	});

	it('is the pill until another style is chosen', () => {
		render(StatusChip, { status: 'Completed' });

		expect(document.querySelector('.ct-status')?.getAttribute('data-look')).toBe('pill');
		expect(line()).toBeUndefined();
	});

	it('fills the line with the progress, and in full once completed', async () => {
		const progress = { percent: 45, paused: false };
		const { rerender } = await render(StatusChip, { status: 'In progress', progress, look: 'line' });
		expect(line()).toBe('45%');

		await rerender({ status: 'Completed', progress: null, look: 'line' });
		expect(line()).toBe('100%');

		await rerender({ status: 'Planning', progress: null, look: 'line' });
		expect(line()).toBe('0%');
	});

	it('draws no line when the progress is not known', () => {
		render(StatusChip, { status: 'In progress', look: 'line' });

		expect(line()).toBeUndefined();
		expect(document.querySelector('.ct-status__mark')).not.toBeNull();
	});

	it.each(['pill', 'tab', 'line', 'top_tab'] as const)('fills the %s with the progress on hover only', async (look) => {
		const progress = { percent: 45, paused: false };
		render(StatusChip, { status: 'In progress', progress, look });
		const chip = document.querySelector<HTMLElement>('.ct-status')!;
		const link = document.createElement('a');
		link.href = '#card';
		link.style.cssText = 'display: block; padding-top: 60px';
		chip.replaceWith(link);
		link.append(chip);
		const cut = () => getComputedStyle(chip.querySelector('.ct-status__fill')!).clipPath;

		expect(chip.querySelector('.ct-status__mark')?.getAttribute('title')).toBe('In progress, 45%');
		expect(cut()).toMatch(/^inset\(0(px|%)? 100% /);
		await userEvent.hover(link);
		await expect.poll(cut).toMatch(look === 'tab' ? /^inset\(0(px|%)? 46\.2% / : /^inset\(0(px|%)? 55% /);
	});

	it('has nothing to fill without a known progress', () => {
		render(StatusChip, { status: 'Completed', look: 'tab' });

		expect(document.querySelector('.ct-status__fill')).toBeNull();
	});

	it('keeps its room under a poster without a status, and draws nothing', () => {
		render(StatusChip, { status: null });

		expect(document.querySelector<HTMLElement>('.ct-status')?.offsetHeight).toBe(10);
		expect(document.querySelector('.ct-status__mark')).toBeNull();
	});
});
