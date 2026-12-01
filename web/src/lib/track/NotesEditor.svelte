<script lang="ts">
	import { renderMarkdown } from './markdown.ts';
	import { tt } from './strings.ts';

	/**
	 * Notes with Write and Preview (the Django dialog's markdown_notes.html):
	 * a toolbar that wraps the selection in Markdown, and the rendered note.
	 */
	let {
		id,
		value,
		placeholder,
		oninput
	}: { id: string; value: string; placeholder: string; oninput: (value: string) => void } = $props();

	let mode = $state<'write' | 'preview'>('write');
	let area = $state<HTMLTextAreaElement>();

	type Action = 'heading' | 'bold' | 'italic' | 'code' | 'link' | 'quote' | 'ul' | 'ol';
	const actions: { key: Action; label: string; text: string }[] = [
		{ key: 'heading', label: tt.mdHeading, text: 'H' },
		{ key: 'bold', label: tt.mdBold, text: 'B' },
		{ key: 'italic', label: tt.mdItalic, text: 'I' },
		{ key: 'code', label: tt.mdCode, text: '<>' },
		{ key: 'link', label: tt.mdLink, text: tt.mdLink },
		{ key: 'quote', label: tt.mdQuote, text: '›' },
		{ key: 'ul', label: tt.mdBulleted, text: 'UL' },
		{ key: 'ol', label: tt.mdNumbered, text: 'OL' }
	];

	function apply(action: Action) {
		const field = area;
		if (!field) return;
		const start = field.selectionStart;
		const end = field.selectionEnd;
		const picked = value.slice(start, end);
		let insert: string;
		let select: [number, number];
		const wrap = (before: string, after: string, fallback: string) => {
			const text = picked || fallback;
			insert = `${before}${text}${after}`;
			select = [start + before.length, start + before.length + text.length];
		};
		const prefix = (mark: (index: number) => string, fallback: string) => {
			const lines = (picked || fallback).split('\n');
			insert = lines.map((line, index) => `${mark(index)}${line}`).join('\n');
			select = [start, start + insert.length];
		};
		if (action === 'bold') wrap('**', '**', tt.mdBold.toLowerCase());
		else if (action === 'italic') wrap('*', '*', tt.mdItalic.toLowerCase());
		else if (action === 'code') wrap('`', '`', 'code');
		else if (action === 'link') wrap('[', '](https://)', tt.mdLink.toLowerCase());
		else if (action === 'heading') prefix(() => '### ', tt.mdHeading);
		else if (action === 'quote') prefix(() => '> ', tt.mdQuote);
		else if (action === 'ul') prefix(() => '- ', '');
		else prefix((index) => `${index + 1}. `, '');
		const next = value.slice(0, start) + insert! + value.slice(end);
		oninput(next);
		requestAnimationFrame(() => {
			field.focus();
			field.setSelectionRange(select![0], select![1]);
		});
	}
</script>

<div class="ct-notes">
	<div class="ct-notes__bar">
		<div class="ct-notes__modes" role="tablist">
			<button type="button" role="tab" aria-selected={mode === 'write'} onclick={() => (mode = 'write')}>
				{tt.mdWrite}
			</button>
			<button type="button" role="tab" aria-selected={mode === 'preview'} onclick={() => (mode = 'preview')}>
				{tt.mdPreview}
			</button>
		</div>
		{#if mode === 'write'}
			<div class="ct-notes__tools" role="toolbar" aria-label={tt.mdFormatting} aria-controls={id}>
				{#each actions as action (action.key)}
					<button
						type="button"
						class={['ct-notes__tool', `is-${action.key}`]}
						title={action.label}
						aria-label={action.label}
						onclick={() => apply(action.key)}
					>
						{action.text}
					</button>
				{/each}
			</div>
		{/if}
	</div>
	{#if mode === 'write'}
		<textarea
			bind:this={area}
			{id}
			class="ct-notes__area"
			{placeholder}
			{value}
			oninput={(event) => oninput(event.currentTarget.value)}></textarea>
	{:else}
		<!-- renderMarkdown escapes the note before adding its own tags. -->
		<div class="ct-notes__preview">
			{#if value.trim()}
				{@html renderMarkdown(value)}
			{:else}
				<p class="ct-notes__empty">{tt.mdNothing}</p>
			{/if}
		</div>
	{/if}
</div>
<p class="ct-track__help">{tt.mdSupported}</p>
