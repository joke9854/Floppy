import { afterEach, describe, expect, it, vi } from 'vitest';
import '#lib/styles/screen.css';
import { fadeIn } from './fade.ts';

// Two pictures the browser has not loaded yet, drawn here so they need no server.
const picture = (colour: string) => {
	const canvas = document.createElement('canvas');
	canvas.width = canvas.height = 8;
	const context = canvas.getContext('2d')!;
	context.fillStyle = colour;
	context.fillRect(0, 0, 8, 8);
	return canvas.toDataURL();
};

function mount(src: string, onbroken?: () => void) {
	const img = document.createElement('img');
	img.className = 'ct-fade-img';
	img.style.cssText = 'width:40px;height:60px;object-fit:cover';
	img.src = src;
	document.body.append(img);
	return { img, action: fadeIn(img, onbroken) };
}

const settled = (img: HTMLImageElement) => vi.waitFor(() => expect(['loaded', 'faded']).toContain(img.dataset.picture));
const hidden = (img: HTMLImageElement) => getComputedStyle(img).objectPosition.startsWith('-');

describe('fadeIn', () => {
	afterEach(() => (document.body.innerHTML = ''));

	it('takes the old picture away as soon as the source changes', async () => {
		const { img } = mount(picture('red'));
		await settled(img);
		expect(hidden(img)).toBe(false);

		// A server that never answers: the new picture stays on its way.
		img.src = 'http://192.0.2.1/slow.jpg';
		await Promise.resolve();
		expect(img.dataset.picture).toBe('');
		expect(hidden(img)).toBe(true);
		await vi.waitFor(() => expect(img.dataset.picture).toBe('waiting'));

		img.src = picture('blue');
		await settled(img);
		expect(hidden(img)).toBe(false);
	});

	it('keeps the picture when the page rewrites its classes', async () => {
		const { img } = mount(picture('red'));
		await settled(img);
		img.className = 'ct-fade-img is-blurred';
		expect(hidden(img)).toBe(false);
	});

	it('reports a picture that does not load, and shows the next one', async () => {
		const onbroken = vi.fn();
		const { img } = mount('data:image/png;base64,AAAA', onbroken);
		await vi.waitFor(() => expect(img.dataset.picture).toBe('broken'));
		expect(onbroken).toHaveBeenCalledOnce();
		expect(getComputedStyle(img).visibility).toBe('hidden');

		img.src = picture('blue');
		await settled(img);
		expect(getComputedStyle(img).visibility).toBe('visible');
	});
});
