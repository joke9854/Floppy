/**
 * Fade a poster in once it has decoded (M7); load and error both reveal it. An
 * image that cannot load is hidden, so its frame shows instead of the browser's
 * broken-image mark; `onbroken` lets a page draw its own placeholder.
 */
export function fadeIn(img: HTMLImageElement, onbroken?: () => void) {
	const reveal = () => img.classList.add('is-loaded');
	const fail = () => {
		img.classList.add('is-broken');
		onbroken?.();
	};
	if (img.complete) {
		reveal();
		// It failed before the page hydrated. An SVG can have no natural size.
		if (img.currentSrc && !img.naturalWidth && !/^data:|\.svg(\?|$)/.test(img.currentSrc)) fail();
		return;
	}
	const clean = () => img.classList.remove('is-broken');
	img.addEventListener('load', reveal, { once: true });
	img.addEventListener('load', clean);
	img.addEventListener('error', fail, { once: true });
	return {
		destroy() {
			img.removeEventListener('load', reveal);
			img.removeEventListener('load', clean);
			img.removeEventListener('error', fail);
		}
	};
}
