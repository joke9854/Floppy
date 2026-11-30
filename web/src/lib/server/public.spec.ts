import { describe, expect, it } from 'vitest';
import { isPublicPath } from './public.ts';

describe('signed-out pages', () => {
	it('opens sign in, a profile and a list page', () => {
		expect(isPublicPath('/login')).toBe(true);
		expect(isPublicPath('/user/someone')).toBe(true);
		expect(isPublicPath('/list/7')).toBe(true);
		expect(isPublicPath('/list/my-list')).toBe(true);
	});

	it("keeps everything else behind sign in, a list's other pages too", () => {
		for (const path of [
			'/',
			'/lists',
			'/list/7/add',
			'/list/7/recommend',
			'/list/create',
			'/list/edit',
			'/user',
			'/user/a/b'
		]) {
			expect(isPublicPath(path), path).toBe(false);
		}
	});
});
