// See https://svelte.dev/docs/kit/types#app.d.ts
import type { SessionUser } from '#lib/server/session.ts';

declare global {
	/** The app's base path, from vite.config.ts (empty: the site's root since P5-D). */
	const __FLOPPY_BASE__: string;

	namespace App {
		interface Error {
			message: string;
			/** A Settings page that fixes it (a provider with no credentials: `metadata`). */
			settings?: string;
			/** Django draws this page (v2 P5-D): an in-app navigation loads it in full. */
			django?: boolean;
		}
		interface Locals {
			/** The signed-in user (allauth headless), or null. */
			user: SessionUser | null;
			/** Set by `djangoAnswers`: Django draws this page (v2 P5-D). */
			djangoAnswers?: boolean;
		}
		interface PageState {
			/** The open Integrations panel (shallow routing). */
			open?: string;
		}
	}
}

export {};
