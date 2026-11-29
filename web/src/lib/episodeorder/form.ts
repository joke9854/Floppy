import type { components } from '#lib/api/client.ts';

/** A tracked show's Episode ordering page (P4-P1), before a preview. */
export type EpisodeOrderingScreen = components['schemas']['EpisodeOrderingScreen'];

/** An episode of the previewed order (the Django form's options). */
export type OrderEpisode = {
	provider_episode_id: string;
	season_number: number;
	episode_number: number;
	title: string;
};

/** A viewing to place in the new order, with the destination the preview proposes. */
export type OrderWatch = {
	id: number;
	title: string;
	start_date: string | null;
	end_date: string | null;
	score: string | number | null;
	status: string;
	notes: string;
	proposed: string[];
};

/** What the Django form answers a Preview with (`app.episode_order_views._preview_json`). */
export type OrderPreview = {
	order: { id: number; label: string };
	token: string;
	episodes: OrderEpisode[];
	watches: OrderWatch[];
};

/** One viewing's choices in the form. `combine` is the viewing it joins; its own id keeps it apart. */
export type WatchChoice = { episodes: string[]; combine: number; archive: boolean };

/** The form's starting choices: the proposed destinations, every viewing kept apart. */
export function initialChoices(preview: OrderPreview): Record<number, WatchChoice> {
	return Object.fromEntries(
		preview.watches.map((watch) => [watch.id, { episodes: [...watch.proposed], combine: watch.id, archive: false }])
	);
}

/** The fields the Django form's Apply posts (`episodes_<id>`, `combine_<id>`, `archive_<id>`). */
export function applyFields(
	preview: OrderPreview,
	choices: Record<number, WatchChoice>
): Record<string, string | string[]> {
	const fields: Record<string, string | string[]> = {
		action: 'apply',
		order_id: String(preview.order.id),
		token: preview.token
	};
	for (const watch of preview.watches) {
		const choice = choices[watch.id] ?? { episodes: [], combine: watch.id, archive: false };
		fields[`episodes_${watch.id}`] = choice.episodes;
		fields[`combine_${watch.id}`] = String(choice.combine);
		if (choice.archive) fields[`archive_${watch.id}`] = 'on';
	}
	return fields;
}

/** An episode as the Django form lists it: `S1 E2 — Title`. */
export function episodeLabel(episode: OrderEpisode): string {
	return `S${episode.season_number} E${episode.episode_number} — ${episode.title}`;
}
