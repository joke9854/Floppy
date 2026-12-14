import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';
import { playwright } from '@vitest/browser-playwright';
import adapter from '@sveltejs/adapter-node';
import { sveltekit } from '@sveltejs/kit/vite';
import { appVersion } from './scripts/app-version.js';

// The web app serves the site's root since the cutover (v2 P5-D); Django
// answers what it has no page for (lib/server/fallback.ts). Vitest's browser
// runner runs at the root too.
const base = '';

// Paths only Django answers, sent straight to it, as nginx does
// (docs/plans/p5-cutover.md). Everything else reaches the web app, which
// passes on to Django what no web page answers.
export const DJANGO_ONLY = [
	'/api/',
	'/_allauth/',
	'/accounts/',
	'/o/',
	'/admin/',
	'/static/',
	'/image-cache/',
	'/health/',
	'/webhook/',
	'/stremio-addon/',
	'/rss/',
	'/apis/',
	'/select2/',
	'/jsi18n/',
	'/serviceworker.js'
];

// `npm run dev`: the fallback is on, as in production.
if (!process.env.VITEST) process.env.FLOPPY_DJANGO_FALLBACK ??= '1';

export default defineConfig({
	define: { __FLOPPY_BASE__: JSON.stringify(base) },
	// `npm run dev` only: Django's own paths go to a local Django, as nginx
	// does in the container, so signing in and the Django pages work in dev.
	server: {
		proxy: Object.fromEntries(
			DJANGO_ONLY.map((path) => [
				path,
				{ target: process.env.FLOPPY_DJANGO_ORIGIN ?? 'http://127.0.0.1:8001', xfwd: true }
			])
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
