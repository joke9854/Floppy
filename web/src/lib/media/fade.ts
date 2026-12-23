/** One picture's own reset, for the shared observer below. */
const resets = new WeakMap<Node, () => void>();
let sources: MutationObserver | undefined;
let onScreen: IntersectionObserver | undefined;

/**
 * Load a picture without it changing or popping in: until it has loaded its
 * box is a skeleton (screen.css), which pulses while it is on screen, then the
 * picture fades in. One already loaded shows at once.
 *
 * A page that opens another title keeps its image elements, and a browser
 * draws an element's old picture until the new one has loaded. So a new `src`
 * goes back to the skeleton at once.
 *
 * An image that cannot load is hidden, so its frame shows instead of the
 * browser's broken-image mark; `onbroken` lets a page draw its own placeholder.
 */
export function fadeIn(img: HTMLImageElement, onbroken?: () => void) {
	// An attribute, not a class: a page that changes the image's classes rewrites them all.
	const settle = (state: '' | 'loaded' | 'faded' | 'broken') => {
		img.dataset.picture = state;
		onScreen?.unobserve(img);
	};
	const loaded = () => {
		if (img.dataset.picture !== 'loaded') settle('faded');
	};
	const failed = () => {
		settle('broken');
		onbroken?.();
	};
	const wait = () => {
		settle('');
		onScreen ??= new IntersectionObserver((entries) => {
			for (const entry of entries) {
				const { dataset } = entry.target as HTMLElement;
				// It may have loaded since.
				if (!dataset.picture || dataset.picture === 'waiting') {
					dataset.picture = entry.isIntersecting ? 'waiting' : '';
				}
			}
		});
		onScreen.observe(img);
	};

	if (!img.complete) wait();
	// It failed before the page hydrated. An SVG can have no natural size.
	else if (img.currentSrc && !img.naturalWidth && !/^data:|\.svg(\?|$)/.test(img.currentSrc)) failed();
	else settle('loaded');

	img.addEventListener('load', loaded);
	img.addEventListener('error', failed);
	sources ??= new MutationObserver((changes) => {
		for (const node of new Set(changes.map((change) => change.target))) resets.get(node)?.();
	});
	sources.observe(img, { attributeFilter: ['src', 'srcset'] });
	resets.set(img, wait);

	return {
		update(next?: () => void) {
			onbroken = next;
		},
		destroy() {
			resets.delete(img);
			onScreen?.unobserve(img);
			img.removeEventListener('load', loaded);
			img.removeEventListener('error', failed);
		}
	};
}
