import { describe, expect, it } from 'vitest';
import { formErrors, headlessErrors, providerAction } from './screen.ts';

describe('account pages (P4-P5)', () => {
	it("posts a provider's sign-in with next", () => {
		const provider = { id: 'x', name: 'X', login_url: '/accounts/x/login/?process=login' };
		expect(providerAction(provider, '/next/')).toBe('/accounts/x/login/?process=login&next=%2Fnext%2F');
		expect(providerAction({ ...provider, login_url: '/accounts/x/login/' }, '/next/')).toBe(
			'/accounts/x/login/?next=%2Fnext%2F'
		);
	});

	it("reads allauth's and the recovery API's errors by field", () => {
		expect(
			headlessErrors({
				errors: [
					{ param: 'password', message: 'Too short.' },
					{ param: 'password', message: 'Too common.' },
					{ message: 'Whole form.' }
				]
			})
		).toEqual({ password: 'Too short.', '': 'Whole form.' });
		expect(
			formErrors({ errors: { __all__: ['Unable to verify recovery details.'], new_password2: ['No match.'] } })
		).toEqual({ '': 'Unable to verify recovery details.', new_password2: 'No match.' });
		expect(headlessErrors(null)).toEqual({});
	});
});
