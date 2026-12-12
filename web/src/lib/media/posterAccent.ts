/**
 * The poster accent (the Django page's posterAccent.js, CineTrack's
 * rememberPosterAccent): the poster's dominant vivid hue becomes
 * --poster-accent (and --poster-accent-text, lifted 32% towards white) on
 * the page, which the hero's main button and the season progress wear.
 * Results are cached per poster URL under the Django page's own key, so
 * both sites agree; a poster that can't be read (no CORS, greyscale art)
 * sets nothing, and CSS falls back to var(--color-accent).
 */
const CACHE_PREFIX = 'floppy:poster-accent:v1:';
const NONE = 'none';

function readCache(src: string): string | null {
	try {
		return localStorage.getItem(CACHE_PREFIX + src);
	} catch {
		return null;
	}
}

function writeCache(src: string, value: string): void {
	try {
		localStorage.setItem(CACHE_PREFIX + src, value);
	} catch {
		// Private mode or full storage: the colour is just recomputed.
	}
}

function rgbToHsv(r: number, g: number, b: number): [number, number, number] {
	const max = Math.max(r, g, b);
	const min = Math.min(r, g, b);
	const delta = max - min;
	let hue = 0;
	if (delta) {
		if (max === r) hue = ((g - b) / delta) % 6;
		else if (max === g) hue = (b - r) / delta + 2;
		else hue = (r - g) / delta + 4;
		hue = (hue * 60 + 360) % 360;
	}
	return [hue, max ? delta / max : 0, max / 255];
}

function hsvToRgb(h: number, s: number, v: number): number[] {
	const c = v * s;
	const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
	const m = v - c;
	const [r, g, b] =
		h < 60
			? [c, x, 0]
			: h < 120
				? [x, c, 0]
				: h < 180
					? [0, c, x]
					: h < 240
						? [0, x, c]
						: h < 300
							? [x, 0, c]
							: [c, 0, x];
	return [r + m, g + m, b + m].map((value) => Math.round(value * 255));
}

/** Twelve 30-degree hue bands weighted by saturation² × value; greys, near-black and near-white are skipped. */
function sample(img: HTMLImageElement): number[] | null {
	const canvas = document.createElement('canvas');
	canvas.width = 48;
	canvas.height = 72;
	const context = canvas.getContext('2d', { willReadFrequently: true });
	if (!context) return null;
	context.drawImage(img, 0, 0, canvas.width, canvas.height);
	const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data;
	const weights = new Array<number>(12).fill(0);
	const sums = Array.from({ length: 12 }, () => [0, 0]);
	let counted = 0;
	for (let index = 0; index < pixels.length; index += 4) {
		const [hue, saturation, value] = rgbToHsv(pixels[index], pixels[index + 1], pixels[index + 2]);
		counted += 1;
		if (saturation < 0.1 || value < 0.15 || value > 0.97) continue;
		const band = Math.min(11, Math.floor(hue / 30));
		const weight = saturation * saturation * value;
		weights[band] += weight;
		sums[band][0] += saturation * weight;
		sums[band][1] += hue * weight;
	}
	const best = weights.indexOf(Math.max(...weights));
	if (!counted || weights[best] / counted < 0.004) return null;
	const saturation = Math.min(0.75, Math.max(0.45, sums[best][0] / weights[best]));
	return hsvToRgb(sums[best][1] / weights[best], saturation, 0.82);
}

function apply(scope: HTMLElement, value: string | null): void {
	if (!value || value === NONE) {
		scope.style.removeProperty('--poster-accent');
		scope.style.removeProperty('--poster-accent-text');
		return;
	}
	const rgb = value.split(',').map(Number);
	const lifted = rgb.map((channel) => Math.round(channel + (255 - channel) * 0.32));
	scope.style.setProperty('--poster-accent', `rgb(${rgb.join(' ')})`);
	scope.style.setProperty('--poster-accent-text', `rgb(${lifted.join(' ')})`);
}

/**
 * `use:posterAccent={url}` on the page's scope: samples `url` (a CORS
 * load of its own, so the visible poster never needs CORS).
 */
// TMDB's smallest poster, as the Django page samples: a URL of its own, so
// the visible poster's cached (non-CORS) copy never answers the CORS load,
// and the same cache key as the Django page. Like the Django page, only TMDB
// posters are sampled: other hosts (ComicVine) refuse the CORS load.
function sampleUrl(src: string): string {
	const tmdb = /(image\.tmdb\.org\/t\/p\/)([wh]\d+|original)\//;
	return tmdb.test(src) ? src.replace(tmdb, '$1w92/') : '';
}

export function posterAccent(scope: HTMLElement, url: string | null | undefined) {
	let current = '';
	function resolve(poster: string | null | undefined) {
		const src = poster ? sampleUrl(poster) : '';
		if (!src) {
			if (current) apply(scope, null);
			current = '';
			return;
		}
		if (src === current) return;
		current = src;
		const cached = readCache(src);
		if (cached) {
			apply(scope, cached);
			return;
		}
		apply(scope, null);
		const img = new Image();
		img.crossOrigin = 'anonymous';
		img.decoding = 'async';
		img.onload = () => {
			if (current !== src) return;
			try {
				const rgb = sample(img);
				const value = rgb ? rgb.join(',') : NONE;
				writeCache(src, value);
				apply(scope, value);
			} catch {
				// A tainted canvas: keep the app accent, uncached.
			}
		};
		// A copy cached without CORS fails the load: retry once past the cache.
		img.onerror = () => {
			if (current !== src || img.src !== src) return;
			img.src = `${src}${src.includes('?') ? '&' : '?'}accent=1`;
		};
		img.src = src;
	}
	resolve(url);
	return { update: resolve };
}
