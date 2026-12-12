import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';
import { playwright } from '@vitest/browser-playwright';
import adapter from '@sveltejs/adapter-node';
import { sveltekit } from '@sveltejs/kit/vite';
import { appVersion } from './scripts/app-version.js';

// Served beside the Django pages until the cutover (v2 P5). Vitest's browser
// runner cannot reach its page under a base path, and the tests don't depend
// on it, so tests run at the root.
const base = process.env.VITEST ? '' : '/next';

export default defineConfig({
	define: { __FLOPPY_BASE__: JSON.stringify(base) },
	// `npm run dev` only: Django's own paths go to a local Django, as nginx
	// does in the container, so signing in and the Django pages work in dev.
	server: {
		proxy: Object.fromEntries(
			// The Django endpoints the web posts to (same origin behind nginx in production).
			[
				'/api',
				'/_allauth',
				'/accounts',
				// OAuth authorize (an app's sign-in returns there from the web login).
				'/o/',
				'/static',
				'/image-cache',
				'/bulk',
				'/list/',
				'/tag_bulk_toggle',
				'/tag_delete',
				'/medialist',
				'/media_save',
				'/media_delete',
				'/media_rewatch',
				'/episode_save',
				// The tracker dialogs (P4-D2b).
				'/music/artist/save',
				'/music/artist/delete',
				'/music/album/save',
				'/music/album/delete',
				'/podcast/show/save',
				'/podcast/show/delete',
				// The Episode Plays tab (P4-D3).
				'/episode_bulk_save',
				'/music/bulk_save',
				// The Discover tab (P4-D4).
				'/discover/toggle-hidden',
				// Discover's quick actions and Refresh (P4-G).
				'/discover/action',
				'/discover/refresh',
				// A Discover card's Lists dialog (P4-G2).
				'/lists_modal/',
				'/list_item_toggle',
				// The detail hero's status menu, rating, tags and sync (design review).
				'/media_status',
				'/trackers/',
				'/music/artist/',
				'/music/album/',
				'/music/track/',
				'/update-score/',
				'/update-episode-score/',
				'/tags_modal/',
				'/tag_item_toggle',
				'/tag_create',
				'/details/sync/',
				// Statistics' controls (P4-H).
				'/statistics/',
				// The Collection tab (P4-D5): collection/add/ and collection/<id>/remove/.
				'/collection/',
				// The Metadata tab (P4-D6a).
				'/details/provider/',
				'/details/language/',
				'/details/image/',
				'/details/metadata/',
				// The Metadata tab's searches (P4-D6b).
				'/details/remap-search/',
				'/details/remap/',
				'/details/library-move-search/',
				'/details/library-move/',
				'/details/hardcover-editions/',
				'/details/hardcover-edition/',
				'/details/music/album/',
				// Convert to Grouped Series (P4-D6c).
				'/details/migrate/',
				// The Activity History dialog's Delete (P4-D7).
				'/media/history/',
				// History's Load more (P4-E).
				'/history/day/',
				// Calendar's Fetch New Releases (P4-F).
				'/reload_calendar',
				// Settings forms and the exclusion search (P4-J).
				'/settings/',
				'/notifications/search/',
				// Export, Advanced and the Letterboxd download (P4-J2).
				'/create_export_schedule',
				'/delete_export_schedule',
				'/export/csv/letterboxd',
				'/bulk_delete_by_media_type',
				'/clear_search_cache',
				'/clear_history_cache',
				'/clear_statistics_cache',
				'/clear_discover_cache',
				'/clear_all_caches',
				'/update_tmdb_proxy',
				// Integrations and the RSS preview (P4-J3).
				'/regenerate_token',
				'/update_plex_usernames',
				'/update_plex_webhook_libraries',
				'/update_plex_webhook_share',
				'/toggle_plex_webhook_share',
				'/delete_plex_webhook_share',
				'/update_jellyfin_webhook_events',
				'/jellyfin/',
				'/sync/',
				'/matches/',
				'/rss/preview',
				// A tracked show's Episode ordering page, linked from the show page.
				'/tv/',
				// First-run setup's step forms (P4-P6); the web's steps are under /next/setup.
				'/setup/',
				// Create Custom Entry's form (P4-M3a).
				'/create',
				// Import (P4-K): the import forms and the run/schedule actions.
				'/import/',
				'/delete_import_schedule',
				'/cancel_import_run/',
				'/rollback_import_run/',
				'/bulk_delete_by_import_source/'
			].map((path) => [path, { target: process.env.FLOPPY_DJANGO_ORIGIN ?? 'http://127.0.0.1:8001', xfwd: true }])
		)
	},
	plugins: [
		tailwindcss(),
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) => (filename.split(/[/\\]/).includes('node_modules') ? undefined : true)
			},
			adapter: adapter(),
			paths: { base },
			// A hash of the web app's own files: a Django-only commit keeps the
			// version, so open tabs are not asked to reload for nothing. Checked
			// on focus, on server responses and every 15 minutes.
			version: { name: appVersion(import.meta.dirname), pollInterval: 15 * 60 * 1000 }
		})
	],
	test: {
		expect: { requireAssertions: true },
		projects: [
			{
				extends: './vite.config.ts',
				// Components loaded with import() (the Library filter menu, the
				// detail sections, the trailer player) pull these in mid-run; a
				// dependency Vite finds then reloads the browser test run.
				optimizeDeps: {
					include: [
						'bits-ui',
						'@lucide/svelte/icons/arrow-down',
						'@lucide/svelte/icons/arrow-up',
						'@lucide/svelte/icons/check',
						'@lucide/svelte/icons/chevron-left',
						'@lucide/svelte/icons/chevron-right',
						'@lucide/svelte/icons/columns-3',
						'@lucide/svelte/icons/eye-off',
						'@lucide/svelte/icons/funnel',
						'@lucide/svelte/icons/info',
						'@lucide/svelte/icons/minus',
						'@lucide/svelte/icons/plus',
						'@lucide/svelte/icons/play',
						'@lucide/svelte/icons/repeat',
						'@lucide/svelte/icons/star',
						'@lucide/svelte/icons/ellipsis',
						'@lucide/svelte/icons/settings-2',
						'@lucide/svelte/icons/layout-grid',
						'@lucide/svelte/icons/table-2',
						'@lucide/svelte/icons/x'
					]
				},
				test: {
					name: 'client',
					browser: {
						enabled: true,
						provider: playwright(),
						instances: [{ browser: 'chromium', headless: true }],
						// Windows reserves the default port (63315) on some machines.
						...(process.env.VITEST_BROWSER_PORT ? { api: Number(process.env.VITEST_BROWSER_PORT) } : {})
					},
					include: ['src/**/*.svelte.{test,spec}.{js,ts}'],
					exclude: ['src/lib/server/**']
				}
			},

			{
				extends: './vite.config.ts',
				test: {
					name: 'server',
					environment: 'node',
					include: ['src/**/*.{test,spec}.{js,ts}'],
					exclude: ['src/**/*.svelte.{test,spec}.{js,ts}']
				}
			}
		]
	}
});
