import { describe, expect, it } from 'vitest';
import { applyFields, episodeLabel, initialChoices, type OrderPreview } from './form.ts';

const preview: OrderPreview = {
	order: { id: 7, label: 'TMDB (Aired)' },
	token: 'abc',
	episodes: [
		{ provider_episode_id: 'e1', season_number: 1, episode_number: 1, title: 'Pilot' },
		{ provider_episode_id: 'e2', season_number: 1, episode_number: 2, title: 'Second' }
	],
	watches: [
		{
			id: 3,
			title: 'Pilot',
			start_date: null,
			end_date: null,
			score: null,
			status: 'Completed',
			notes: '',
			proposed: ['e1']
		},
		{
			id: 4,
			title: 'Pilot',
			start_date: null,
			end_date: null,
			score: null,
			status: 'Completed',
			notes: '',
			proposed: []
		}
	]
};

describe('episode ordering form', () => {
	it('starts from the proposed destinations, every viewing apart', () => {
		expect(initialChoices(preview)).toEqual({
			3: { episodes: ['e1'], combine: 3, archive: false },
			4: { episodes: [], combine: 4, archive: false }
		});
	});

	it('posts the Django form fields, archive only when ticked', () => {
		const choices = initialChoices(preview);
		choices[4] = { episodes: ['e1', 'e2'], combine: 3, archive: true };
		expect(applyFields(preview, choices)).toEqual({
			action: 'apply',
			order_id: '7',
			token: 'abc',
			episodes_3: ['e1'],
			combine_3: '3',
			episodes_4: ['e1', 'e2'],
			combine_4: '3',
			archive_4: 'on'
		});
	});

	it('labels an episode as the Django form does', () => {
		expect(episodeLabel(preview.episodes[1])).toBe('S1 E2 — Second');
	});
});
