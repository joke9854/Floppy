import type { components } from '#lib/api/client.ts';

/** GET /api/v1/statistics/recap/screen/ (P4-O3). */
export type RecapScreen = components['schemas']['RecapScreen'];
export type Recap = components['schemas']['RecapScreenCard'];

/** The Monthly recap page's strings (P4-O3), as the Django page words them. */
export const rc = {
	pageTitle: (month: string) => `${month} recap - Floppy`,
	month: 'Month',
	previous: 'Previous month',
	next: 'Next month',
	counting: 'Still counting this month. Reload in a minute for the full recap.',
	eyebrow: 'Monthly recap',
	caption: 'watched and played',
	top: (label: string) => `Top ${label}`,
	episodes: (count: number) => `${count} ${count === 1 ? 'ep' : 'eps'}`,
	empty: 'Nothing tracked this month yet.',
	save: 'Save image',
	all: 'All statistics'
} as const;

/** A top entry's right-hand note: its episodes, else its time. */
export function entryMeta(entry: { episodes: number; duration: string }): string {
	return entry.episodes ? rc.episodes(entry.episodes) : entry.duration;
}

const WIDTH = 1080;
const HEIGHT = 1350;
const PAD = 88;

export type RecapColors = { background: string; text: string; muted: string; accent: string; font: string };

function fit(ctx: CanvasRenderingContext2D, text: string, maxWidth: number): string {
	if (ctx.measureText(text).width <= maxWidth) return text;
	let end = text.length;
	while (end > 0 && ctx.measureText(`${text.slice(0, end)}…`).width > maxWidth) end--;
	return `${text.slice(0, end)}…`;
}

/**
 * The recap card as a 1080×1350 PNG canvas, as the Django page's
 * statisticsRecap.js draws it: text only (posters would need CORS), in the
 * rendered card's colours so every theme matches.
 */
export function drawRecap(recap: Recap, colors: RecapColors): HTMLCanvasElement {
	const { text, muted, accent, font } = colors;
	const canvas = document.createElement('canvas');
	canvas.width = WIDTH;
	canvas.height = HEIGHT;
	const ctx = canvas.getContext('2d')!;
	ctx.fillStyle = colors.background || '#1e1f26';
	ctx.fillRect(0, 0, WIDTH, HEIGHT);
	ctx.textBaseline = 'alphabetic';

	let y = PAD + 30;
	ctx.fillStyle = accent;
	ctx.font = `600 34px ${font}`;
	ctx.fillText(`${rc.eyebrow} · ${recap.month_label}`.toUpperCase(), PAD, y);

	y += 150;
	ctx.fillStyle = text;
	ctx.font = `700 128px ${font}`;
	ctx.fillText(fit(ctx, recap.total_time, WIDTH - PAD * 2), PAD, y);
	y += 60;
	ctx.fillStyle = muted;
	ctx.font = `400 38px ${font}`;
	ctx.fillText(rc.caption, PAD, y);

	if (recap.plays.length) {
		y += 110;
		let x = PAD;
		for (const play of recap.plays) {
			ctx.fillStyle = text;
			ctx.font = `600 64px ${font}`;
			ctx.fillText(String(play.count), x, y);
			const width = Math.max(ctx.measureText(String(play.count)).width, 160);
			ctx.fillStyle = muted;
			ctx.font = `400 32px ${font}`;
			ctx.fillText(play.label, x, y + 44);
			x += width + 110;
		}
		y += 44;
	}

	for (const section of recap.top) {
		if (y > HEIGHT - 260) break;
		y += 100;
		ctx.fillStyle = text;
		ctx.font = `600 40px ${font}`;
		ctx.fillText(rc.top(section.label), PAD, y);
		for (const [index, entry] of section.entries.slice(0, 3).entries()) {
			if (y > HEIGHT - 200) break;
			y += 62;
			const meta = entryMeta(entry);
			ctx.font = `400 36px ${font}`;
			const metaWidth = ctx.measureText(meta).width;
			ctx.fillStyle = muted;
			ctx.fillText(String(index + 1), PAD, y);
			ctx.fillText(meta, WIDTH - PAD - metaWidth, y);
			ctx.fillStyle = text;
			ctx.fillText(fit(ctx, entry.title, WIDTH - PAD * 2 - 60 - metaWidth - 32), PAD + 60, y);
		}
	}

	ctx.fillStyle = muted;
	ctx.font = `600 32px ${font}`;
	ctx.fillText('Floppy', PAD, HEIGHT - PAD + 10);
	return canvas;
}

/** Phones get the share sheet (save to photos); desktops download, as the page. */
export function saveRecap(canvas: HTMLCanvasElement, filename: string, title: string): void {
	canvas.toBlob((blob) => {
		if (!blob) return;
		const file = new File([blob], filename, { type: 'image/png' });
		const touch = matchMedia('(pointer: coarse)').matches;
		if (touch && navigator.canShare?.({ files: [file] })) {
			navigator.share({ files: [file], title }).catch(() => {});
			return;
		}
		const link = document.createElement('a');
		link.href = URL.createObjectURL(blob);
		link.download = filename;
		link.click();
		setTimeout(() => URL.revokeObjectURL(link.href), 1000);
	}, 'image/png');
}
