import type { components } from '#lib/api/client.ts';

/** The Fix match page (P4-P2) before a preview. */
export type MatchFixScreen = components['schemas']['MatchFixScreen'];
/** What previewMatchFix answers: the counts, the episode mapping, the conflicting fields. */
export type MatchPreview = components['schemas']['MatchPreview'];
/** A field set differently on both titles (`scalar_conflicts`). */
export type MatchConflict = { source: unknown; destination: unknown };

/** Movie plays and episode watches, as the Django page adds them up. */
export function playCount(counts: Record<string, number>): number {
	return (counts.movie_plays ?? 0) + (counts.episodes ?? 0);
}

/** A mapping as the Django page's textarea shows it: JSON with sorted keys. */
export function mappingText(mapping: Record<string, unknown>): string {
	return JSON.stringify(Object.fromEntries(Object.entries(mapping).sort(([a], [b]) => a.localeCompare(b))));
}

/** The textarea's mapping, or null when it is not a JSON object. */
export function parseMapping(text: string): Record<string, unknown> | null {
	try {
		const value: unknown = JSON.parse(text.trim() || '{}');
		return value && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
	} catch {
		return null;
	}
}

/** A conflicting value as the Django page prints it (`None` there, a dash here). */
export function conflictValue(value: unknown): string {
	return value === null || value === undefined || value === '' ? '—' : String(value);
}

/** Django's slugify: what a title becomes in a details URL. */
export function slugify(title: string): string {
	return title
		.normalize('NFKD')
		.replace(/[̀-ͯ]/g, '')
		.replace(/[^\w\s-]/g, '')
		.trim()
		.toLowerCase()
		.replace(/[-\s]+/g, '-');
}

/** The details page of the title a correction moved to (Django path; detailHref maps it). */
export function destinationPath(item: { source: string; media_type: string; media_id: string; title: string }): string {
	return `/details/${item.source}/${item.media_type}/${item.media_id}/${slugify(item.title) || 'title'}`;
}
