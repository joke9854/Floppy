import { describe, expect, it } from 'vitest';
import { renderMarkdown } from './markdown.ts';

describe('renderMarkdown', () => {
	it('renders the editor toolbar subset', () => {
		expect(renderMarkdown('# Title\n**bold** and *italic* with `code`')).toBe(
			'<h3>Title</h3><p><strong>bold</strong> and <em>italic</em> with <code>code</code></p>'
		);
		expect(renderMarkdown('- one\n- two\n\n1. first\n2. second')).toBe(
			'<ul><li>one</li><li>two</li></ul><ol><li>first</li><li>second</li></ol>'
		);
		expect(renderMarkdown('> quoted\nline after')).toBe('<blockquote>quoted</blockquote><p>line after</p>');
		expect(renderMarkdown('[site](https://example.com)')).toBe(
			'<p><a href="https://example.com" target="_blank" rel="noopener noreferrer">site</a></p>'
		);
	});

	it('never lets a note inject markup or script links', () => {
		expect(renderMarkdown('<img src=x onerror=alert(1)>')).toBe('<p>&lt;img src=x onerror=alert(1)&gt;</p>');
		expect(renderMarkdown('[x](javascript:alert(1))')).toBe('<p>[x](javascript:alert(1))</p>');
		expect(renderMarkdown('`<b>`')).toBe('<p><code>&lt;b&gt;</code></p>');
	});

	it('keeps line breaks inside a paragraph', () => {
		expect(renderMarkdown('one\ntwo\n\nthree')).toBe('<p>one<br>two</p><p>three</p>');
	});
});
