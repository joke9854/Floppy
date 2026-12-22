// @ts-check
/**
 * Bundle budgets (v2 P3-D): what one page makes the browser download, gzip
 * sizes, from the client build. Run after `npm run build`.
 *
 * A page loads SvelteKit's entry files, its layouts and its page component
 * with their imports and CSS. The route files are found through the nodes
 * SvelteKit generates, so the budget follows the app, not a folder total
 * that grows with every screen.
 *
 * 150 kB for pages with the shell since 2026-12-15, when the user raised
 * it so new features stop fighting a line under 1 kB away. Before: 121 kB
 * (110, then 115 on 2026-11-23 with P4-I1,
 * then 120 on 2026-11-30 before P4-P5, then 121 on 2026-12-09 when the user
 * kept the Settings icons: icons and nav.ts shared by the shell and the
 * settings pages split into extra chunks): every new route grows the shared
 * route table and re-splits shared code, so Library, Discover and the detail
 * page had no headroom left; P4-P4 left the List page at 114.8. New sections
 * still load lazily where they can.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { gzipSync } from 'node:zlib';

const ROOT = new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const CLIENT = join(ROOT, 'build/client');
const VITE_MANIFEST = join(ROOT, '.svelte-kit/output/client/.vite/manifest.json');
const NODES = '.svelte-kit/generated/build/client-optimized/nodes/';

/** Page name, its route files (layouts first), and its gzip budget in kB. */
const PAGES = [
	{
		name: 'Sign-in',
		routes: ['src/routes/+layout.svelte', 'src/routes/login/+page.svelte'],
		budgetKb: 66
	},
	// The other signed-out account pages (P4-P5), on the sign-in budget. 66 since
	// they show Django's poster wall and feature panel.
	{
		name: 'Sign-up',
		routes: ['src/routes/+layout.svelte', 'src/routes/signup/+page.svelte'],
		budgetKb: 66
	},
	{
		name: 'Password recovery',
		routes: ['src/routes/+layout.svelte', 'src/routes/recover/+page.svelte'],
		budgetKb: 66
	},
	{
		name: 'Start page with the shell',
		routes: ['src/routes/+layout.svelte', 'src/routes/(app)/+layout.svelte', 'src/routes/(app)/+page.svelte'],
		budgetKb: 150
	},
	{
		name: 'Library with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/library/[type]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Detail page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/details/[source]/[type]/[id]/[[title]]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Episode page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/details/[source]/tv/[id]/[title]/season/[season]/episode/[episode]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Anime episode page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/details/[source]/anime/[id]/[title]/season/[season]/episode/[episode]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Comic issue page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/details/[source]/comicissue/[id]/[[title]]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'List page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/list/[ref]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Settings with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/settings/[page]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Lists with the shell',
		routes: ['src/routes/+layout.svelte', 'src/routes/(app)/+layout.svelte', 'src/routes/(app)/lists/+page.svelte'],
		budgetKb: 150
	},
	{
		name: 'Statistics with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/statistics/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Discover with the shell',
		routes: ['src/routes/+layout.svelte', 'src/routes/(app)/+layout.svelte', 'src/routes/(app)/discover/+page.svelte'],
		budgetKb: 150
	},
	{
		name: 'Discover See All with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/discover/[type]/[row]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'List Add New Item with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/list/[ref]/add/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Create with the shell',
		routes: ['src/routes/+layout.svelte', 'src/routes/(app)/+layout.svelte', 'src/routes/(app)/create/+page.svelte'],
		budgetKb: 150
	},
	{
		name: 'Episode ordering with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/tv/[id]/episode-ordering/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Fix match with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/matches/[id]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'First-run setup with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/setup/[...path]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Profile with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/user/[username]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Tags with the shell',
		routes: ['src/routes/+layout.svelte', 'src/routes/(app)/+layout.svelte', 'src/routes/(app)/tags/+page.svelte'],
		budgetKb: 150
	},
	{
		name: 'Monthly recap with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/statistics/recap/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Collection with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/collection/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Search with the shell',
		routes: ['src/routes/+layout.svelte', 'src/routes/(app)/+layout.svelte', 'src/routes/(app)/search/+page.svelte'],
		budgetKb: 150
	},
	{
		name: 'Calendar with the shell',
		routes: ['src/routes/+layout.svelte', 'src/routes/(app)/+layout.svelte', 'src/routes/(app)/calendar/+page.svelte'],
		budgetKb: 150
	},
	{
		name: 'History with the shell',
		routes: ['src/routes/+layout.svelte', 'src/routes/(app)/+layout.svelte', 'src/routes/(app)/history/+page.svelte'],
		budgetKb: 150
	},
	{
		name: 'Person page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/person/[source]/[id]/[[name]]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Studio page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/studio/[source]/[id]/[[name]]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Artist page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/details/music/artist/[artistId]/[slug]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Album page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/details/music/artist/[artistId]/[slug]/album/[albumId]/[albumSlug]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Podcast page with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/details/[source]/podcast/[id]/[[title]]/+page.svelte'
		],
		budgetKb: 150
	},
	{
		name: 'Podcast by id with the shell',
		routes: [
			'src/routes/+layout.svelte',
			'src/routes/(app)/+layout.svelte',
			'src/routes/(app)/podcast/show/[id]/+page.svelte'
		],
		budgetKb: 150
	}
];

/** @type {Record<string, {file: string, imports?: string[], css?: string[], isEntry?: boolean, src?: string}>} */
const manifest = JSON.parse(readFileSync(VITE_MANIFEST, 'utf8'));

/** The manifest key of the generated node that renders `route`. */
function nodeFor(route) {
	for (const key of Object.keys(manifest)) {
		if (!key.startsWith(NODES)) continue;
		const source = readFileSync(join(ROOT, key), 'utf8');
		if (source.includes(`/${route}"`)) return key;
	}
	throw new Error(`No client node renders ${route}`);
}

/** Every file a manifest entry loads: itself, its static imports and CSS. */
function closure(keys) {
	const files = new Set();
	const seen = new Set();
	const visit = (key) => {
		if (seen.has(key)) return;
		seen.add(key);
		const entry = manifest[key];
		files.add(entry.file);
		for (const css of entry.css ?? []) files.add(css);
		for (const imported of entry.imports ?? []) visit(imported);
	};
	keys.forEach(visit);
	return files;
}

const entries = Object.keys(manifest).filter((key) => manifest[key].isEntry && !key.startsWith(NODES));
const gzipKb = (file) => gzipSync(readFileSync(join(CLIENT, file))).length / 1024;

let failed = false;
for (const page of PAGES) {
	const files = closure([...entries, ...page.routes.map(nodeFor)]);
	const js = [...files].filter((file) => file.endsWith('.js')).reduce((sum, file) => sum + gzipKb(file), 0);
	const css = [...files].filter((file) => file.endsWith('.css')).reduce((sum, file) => sum + gzipKb(file), 0);
	const total = js + css;
	const ok = total <= page.budgetKb;
	failed ||= !ok;
	console.log(
		`${ok ? 'ok  ' : 'OVER'} ${page.name}: ${total.toFixed(1)} kB gzip (JS ${js.toFixed(1)}, CSS ${css.toFixed(1)}; ${files.size} files) / budget ${page.budgetKb} kB`
	);
}
if (failed) {
	console.error(
		'A page is over its bundle budget. Trim it, or raise the budget in scripts/check-budgets.js on purpose.'
	);
	process.exit(1);
}
