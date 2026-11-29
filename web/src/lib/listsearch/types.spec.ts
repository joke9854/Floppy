import { describe, expect, it } from 'vitest';
import {
	listSearchQuery,
	previewUrl,
	submitFields,
	submitPath,
	type ListPreview,
	type ListSearchResult
} from './types.ts';

const result: ListSearchResult = {
	title: 'The Matrix',
	year: '1999',
	image: '',
	media_type: 'movie',
	source: 'tmdb',
	media_id: '603',
	status: null,
	status_label: null,
	already_in_list: false,
	already_recommended: false
};

const preview = { media_type: 'movie', media_id: '603', source: 'tmdb' } as ListPreview;

describe('list search', () => {
	it('keeps the search in the URL and leaves out what is empty', () => {
		expect(listSearchQuery({})).toBe('');
		expect(listSearchQuery({ q: 'the matrix', media_type: 'movie' })).toBe('?q=the+matrix&media_type=movie');
		expect(listSearchQuery({ q: 'x', page: 1 })).toBe('?q=x');
		expect(listSearchQuery({ q: 'x', page: 2 })).toBe('?q=x&page=2');
	});

	it('asks for a preview and posts to the Django view of each mode', () => {
		expect(previewUrl(7, 'add', result)).toBe(
			'/api/v1/lists/7/search/preview/?mode=add&media_type=movie&media_id=603&source=tmdb'
		);
		expect(submitPath(7, 'add')).toBe('/list/7/add/submit');
		expect(submitPath(7, 'recommend')).toBe('/list/7/recommend/submit');
	});

	it('posts the fields each Django dialog posts', () => {
		expect(submitFields('add', preview, 'ignored')).toEqual({
			media_id: '603',
			media_type: 'movie',
			source: 'tmdb',
			season_number: '',
			episode_number: ''
		});
		expect(submitFields('recommend', preview, 'Watch it')).toEqual({
			media_id: '603',
			media_type: 'movie',
			source: 'tmdb',
			note: 'Watch it'
		});
	});
});
