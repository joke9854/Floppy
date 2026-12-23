import { page } from 'vitest/browser';
import { expect, it } from 'vitest';
import { render } from 'vitest-browser-svelte';
import StatusIconField from './StatusIconField.svelte';

const field = {
	name: 'status_icon_style',
	label: 'Status icon',
	note: "How a title's status shows on its poster.",
	kind: 'select',
	choices: [
		{ value: 'pill', label: 'Pill', hint: 'Small dark pill.' },
		{ value: 'tab', label: 'Tab', hint: 'Colour tab.' },
		{ value: 'line', label: 'Line', hint: 'Icon on a line.' },
		{ value: 'top_tab', label: 'Top tab', hint: 'Colour tab over the top edge.' }
	]
};

it('draws every style and picks one', async () => {
	render(StatusIconField, { field, value: 'pill' } as never);

	const looks = [...document.querySelectorAll('.ct-status')].map((chip) => chip.getAttribute('data-look'));
	expect([...new Set(looks)]).toEqual(['pill', 'tab', 'line', 'top_tab']);

	await expect.element(page.getByRole('radio', { name: /^Pill/ })).toBeChecked();
	await page.getByRole('radio', { name: /^Line/ }).click();
	await expect.element(page.getByRole('radio', { name: /^Line/ })).toBeChecked();
});
