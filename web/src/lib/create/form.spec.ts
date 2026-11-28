import { describe, expect, it } from 'vitest';
import { defaultProgress, emptyState, fieldsFor, formFields, missingParent, progressLabel } from './form.ts';

const statuses = [
	{ value: 'Completed', label: 'Completed' },
	{ value: 'In progress', label: 'In progress' }
];

describe('the create form', () => {
	it('shows the fields the Django page shows for each type', () => {
		expect([...fieldsFor('tv')]).toEqual(['title', 'image', 'score', 'status', 'notes', 'synopsis']);
		expect(fieldsFor('season').has('parentShow')).toBe(true);
		expect(fieldsFor('season').has('title')).toBe(false);
		expect([...fieldsFor('episode')]).toEqual(['parentSeason', 'image', 'episodeNumber', 'endDate']);
		expect(fieldsFor('game').has('progress')).toBe(true);
		expect(fieldsFor('boardgame').has('startDate')).toBe(true);
	});

	it('labels progress and starts it as the page does', () => {
		expect(progressLabel('anime')).toBe('Progress (Episodes)');
		expect(progressLabel('game')).toBe('Progress (Play Time)');
		expect(progressLabel('movie')).toBe('Progress');
		expect(defaultProgress('game')).toBe('');
		expect(defaultProgress('book')).toBe('0');
	});

	it('posts every field, hidden ones included, with the page defaults', () => {
		const state = { ...emptyState(statuses), mediaType: 'movie', title: 'Home Movie', endDate: '2026-11-02' };
		expect(formFields(state)).toEqual({
			media_type: 'movie',
			title: 'Home Movie',
			parent_tv: '',
			season_number: '1',
			parent_season: '',
			episode_number: '1',
			image: '',
			score: '',
			progress: '0',
			status: 'Completed',
			start_date: '',
			end_date: '2026-11-02',
			notes: '',
			synopsis: ''
		});
	});

	it('asks for the parent a season or episode needs', () => {
		const state = emptyState(statuses);
		expect(missingParent(state)).toBeNull();
		expect(missingParent({ ...state, mediaType: 'season' })).toBe('tv');
		expect(missingParent({ ...state, mediaType: 'season', parentTv: '4' })).toBeNull();
		expect(missingParent({ ...state, mediaType: 'episode' })).toBe('season');
	});
});
