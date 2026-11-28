/**
 * Create Custom Entry (P4-M3a): GET /api/v1/create/screen/ and the form the
 * Django page (app/create_entry.html) posts. Typed here until the generated
 * client is refreshed.
 */
export interface CreateOption {
	value: string;
	label: string;
}

export interface CreateScreen {
	media_types: CreateOption[];
	statuses: CreateOption[];
	score_max: number;
}

export interface ParentMatch {
	id: number;
	label: string;
	selected: string;
}

export type CreateField =
	| 'title'
	| 'parentShow'
	| 'parentSeason'
	| 'seasonNumber'
	| 'episodeNumber'
	| 'image'
	| 'score'
	| 'progress'
	| 'status'
	| 'startDate'
	| 'endDate'
	| 'notes'
	| 'synopsis';

/** The fields a media type shows, as the Django page's `showField`. */
export function fieldsFor(mediaType: string): ReadonlySet<CreateField> {
	if (mediaType === 'tv') return new Set(['title', 'image', 'score', 'status', 'notes', 'synopsis']);
	if (mediaType === 'season')
		return new Set(['parentShow', 'image', 'seasonNumber', 'score', 'status', 'notes', 'synopsis']);
	if (mediaType === 'episode') return new Set(['parentSeason', 'image', 'episodeNumber', 'endDate']);
	return new Set(['title', 'image', 'score', 'progress', 'status', 'startDate', 'endDate', 'notes', 'synopsis']);
}

/** The progress field's label, as the page's `getProgressLabel`. */
export function progressLabel(mediaType: string): string {
	if (mediaType === 'anime') return 'Progress (Episodes)';
	if (mediaType === 'manga') return 'Progress (Chapters)';
	if (mediaType === 'game') return 'Progress (Play Time)';
	if (mediaType === 'book') return 'Progress (Pages)';
	return 'Progress';
}

/** A game's progress is play time text ("hh:mm or 111 minutes"); others count from 0. */
export function defaultProgress(mediaType: string): string {
	return mediaType === 'game' ? '' : '0';
}

export interface CreateState {
	mediaType: string;
	title: string;
	parentTv: string;
	parentSeason: string;
	seasonNumber: string;
	episodeNumber: string;
	image: string;
	score: string;
	progress: string;
	status: string;
	startDate: string;
	endDate: string;
	notes: string;
	synopsis: string;
}

export function emptyState(statuses: CreateOption[]): CreateState {
	return {
		mediaType: 'tv',
		title: '',
		parentTv: '',
		parentSeason: '',
		seasonNumber: '1',
		episodeNumber: '1',
		image: '',
		score: '',
		progress: defaultProgress('tv'),
		// The page's select starts on its first status.
		status: statuses[0]?.value ?? '',
		startDate: '',
		endDate: '',
		notes: '',
		synopsis: ''
	};
}

/**
 * The POST the Django page sends: every field, the hidden ones too (the
 * page only hides them), with dates as the date inputs give them
 * (YYYY-MM-DD), unchanged.
 */
export function formFields(state: CreateState): Record<string, string> {
	return {
		media_type: state.mediaType,
		title: state.title,
		parent_tv: state.parentTv,
		season_number: state.seasonNumber,
		parent_season: state.parentSeason,
		episode_number: state.episodeNumber,
		image: state.image,
		score: state.score,
		progress: state.progress,
		status: state.status,
		start_date: state.startDate,
		end_date: state.endDate,
		notes: state.notes,
		synopsis: state.synopsis
	};
}

/** The page's own check before posting: a season needs its show, an episode its season. */
export function missingParent(state: CreateState): 'tv' | 'season' | null {
	if (state.mediaType === 'season' && !state.parentTv) return 'tv';
	if (state.mediaType === 'episode' && !state.parentSeason) return 'season';
	return null;
}
