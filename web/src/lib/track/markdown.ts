/**
 * The notes editor's Preview (the Django dialog's markdown_notes.html): a
 * small Markdown subset rendered from escaped text, so a note can never
 * inject markup. Headings (#, ##, ###), **bold**, *italic*, `code`,
 * [links](https://…) (http and https only), > quotes, - and 1. lists, and
 * paragraphs with line breaks.
 */
function escape(text: string): string {
	return text
		.replace(/&/g, '&amp;')
		.replace(/</g, '&lt;')
		.replace(/>/g, '&gt;')
		.replace(/"/g, '&quot;')
		.replace(/'/g, '&#39;');
}

function inline(text: string): string {
	const codes: string[] = [];
	let html = escape(text).replace(/`([^`]+)`/g, (_, code: string) => {
		codes.push(`<code>${code}</code>`);
		return `\u0000${codes.length - 1}\u0000`;
	});
	html = html
		.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
		.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>')
		.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
	return html.replace(/\u0000(\d+)\u0000/g, (_, index: string) => codes[Number(index)]);
}

export function renderMarkdown(source: string): string {
	const out: string[] = [];
	let paragraph: string[] = [];
	let list: { tag: 'ul' | 'ol'; items: string[] } | null = null;
	let quote: string[] = [];

	const flush = () => {
		if (paragraph.length) out.push(`<p>${paragraph.map(inline).join('<br>')}</p>`);
		paragraph = [];
		if (list) out.push(`<${list.tag}>${list.items.map((item) => `<li>${inline(item)}</li>`).join('')}</${list.tag}>`);
		list = null;
		if (quote.length) out.push(`<blockquote>${quote.map(inline).join('<br>')}</blockquote>`);
		quote = [];
	};

	for (const raw of source.replace(/\r\n?/g, '\n').split('\n')) {
		const line = raw.trimEnd();
		const heading = /^(#{1,3})\s+(.*)$/.exec(line);
		const bullet = /^\s*[-*+]\s+(.*)$/.exec(line);
		const numbered = /^\s*\d+[.)]\s+(.*)$/.exec(line);
		const quoted = /^>\s?(.*)$/.exec(line);
		if (!line.trim()) {
			flush();
		} else if (heading) {
			flush();
			const level = heading[1].length + 2;
			out.push(`<h${level}>${inline(heading[2])}</h${level}>`);
		} else if (bullet || numbered) {
			const tag = bullet ? 'ul' : 'ol';
			if (paragraph.length || quote.length || (list && list.tag !== tag)) flush();
			list ??= { tag, items: [] };
			list.items.push((bullet ?? numbered)![1]);
		} else if (quoted) {
			if (paragraph.length || list) flush();
			quote.push(quoted[1]);
		} else {
			if (list || quote.length) flush();
			paragraph.push(line);
		}
	}
	flush();
	return out.join('');
}
