import type { Component } from 'svelte';
import Box from '@lucide/svelte/icons/box';
import Book from '@lucide/svelte/icons/book';
import BookImage from '@lucide/svelte/icons/book-image';
import BookOpen from '@lucide/svelte/icons/book-open';
import Calendar from '@lucide/svelte/icons/calendar';
import ChartColumn from '@lucide/svelte/icons/chart-column';
import CirclePlus from '@lucide/svelte/icons/circle-plus';
import Compass from '@lucide/svelte/icons/compass';
import Dices from '@lucide/svelte/icons/dices';
import Disc3 from '@lucide/svelte/icons/disc-3';
import Film from '@lucide/svelte/icons/film';
import Gamepad2 from '@lucide/svelte/icons/gamepad-2';
import History from '@lucide/svelte/icons/history';
import House from '@lucide/svelte/icons/house';
import Layers from '@lucide/svelte/icons/layers';
import LayoutGrid from '@lucide/svelte/icons/layout-grid';
import List from '@lucide/svelte/icons/list';
import Mic from '@lucide/svelte/icons/mic';
import Sparkles from '@lucide/svelte/icons/sparkles';
import Tag from '@lucide/svelte/icons/tag';
import Tv from '@lucide/svelte/icons/tv';
import { BASE } from '#lib/paths.ts';
import { t } from '#lib/strings.ts';

export interface NavItem {
	label: string;
	href: string;
	icon: Component;
}

/**
 * Screens not rebuilt yet open the Django page (a full page load: they are
 * not SvelteKit routes). Each moves to `/next/...` when its screen ships (P4).
 */
export const PRIMARY: NavItem[] = [
	{ label: t.home, href: `${BASE}/`, icon: House },
	{ label: t.discover, href: `${BASE}/discover`, icon: Compass },
	{ label: t.calendar, href: `${BASE}/calendar`, icon: Calendar }
];

export const LIBRARY_MORE: NavItem[] = [
	{ label: t.lists, href: `${BASE}/lists`, icon: List },
	{ label: t.collection, href: `${BASE}/collection`, icon: Box },
	{ label: t.tags, href: `${BASE}/tags`, icon: Tag },
	{ label: t.addEntry, href: `${BASE}/create`, icon: CirclePlus }
];

export const YOU: NavItem[] = [
	{ label: t.history, href: `${BASE}/history`, icon: History },
	{ label: t.stats, href: `${BASE}/statistics`, icon: ChartColumn }
];

export const LIBRARY_ICON = LayoutGrid;

export const MEDIA_ICONS: Record<string, Component> = {
	tv: Tv,
	season: Layers,
	movie: Film,
	anime: Sparkles,
	manga: BookOpen,
	game: Gamepad2,
	book: Book,
	comic: BookImage,
	comicissue: BookImage,
	boardgame: Dices,
	music: Disc3,
	podcast: Mic
};

export interface LibraryType {
	media_type: string;
	label: string;
}

/**
 * Library types with a web screen: every Library type since P4-B6 (music,
 * podcasts and comics joined the poster grid's types).
 */
export const WEB_LIBRARY_TYPES = new Set([
	'tv',
	'season',
	'movie',
	'anime',
	'manga',
	'game',
	'book',
	'boardgame',
	'music',
	'podcast',
	'comic'
]);

/** Where a Library type opens: the web screen when it has one, else Django's. */
export function libraryHref(mediaType: string, base: string = BASE): string {
	const type = encodeURIComponent(mediaType);
	return WEB_LIBRARY_TYPES.has(mediaType) ? `${base}/library/${type}` : `/medialist/${type}`;
}

/** The user's Library switch (GET user/sidebar/ `library`) as nav items. */
export function libraryItems(types: LibraryType[]): NavItem[] {
	return types.map((type) => ({
		label: type.label,
		href: libraryHref(type.media_type),
		icon: MEDIA_ICONS[type.media_type] ?? LayoutGrid
	}));
}

/** The cookie naming the Library type last opened, so the server draws the sidebar's link with it. */
export const LAST_LIBRARY_COOKIE = 'floppy_library';

/** The Library type a path shows (/library/<type>), or null elsewhere. */
export function libraryTypeAt(pathname: string, base: string = BASE): string | null {
	const prefix = `${base}/library/`;
	if (!pathname.startsWith(prefix)) return null;
	return decodeURIComponent(pathname.slice(prefix.length).split('/')[0]) || null;
}

/**
 * The sidebar's one Library link: the type opened last while it is still on,
 * else the first. Null when no type is on. The page's own type bar has the rest.
 */
export function libraryEntry(types: LibraryType[], last = '', base: string = BASE): NavItem | null {
	// TV Seasons is a view of TV Shows while both are on.
	const type =
		types.find((item) => item.media_type === last) ??
		(last === 'season' ? types.find((item) => item.media_type === 'tv') : undefined) ??
		types[0];
	return type ? { label: t.library, href: libraryHref(type.media_type, base), icon: LIBRARY_ICON } : null;
}

/** A link to a screen of this app (client navigation), not a Django page. */
export function isAppHref(href: string, base: string = BASE): boolean {
	return href === `${base}/` || href.startsWith(`${base}/`);
}

/**
 * `data-sveltekit-reload` for a link: Django pages load in full; this app's
 * own screens navigate in place ("false").
 */
export function reloadFor(href: string, base: string = BASE): '' | 'false' {
	return isAppHref(href, base) ? 'false' : '';
}

/** Whether a link names the page at `pathname` (Home only at its root). */
export function isCurrentHref(href: string, pathname: string, base: string = BASE): boolean {
	if (!isAppHref(href, base)) return false;
	const path = pathname.endsWith('/') ? pathname : `${pathname}/`;
	if (href === `${base}/`) return path === `${base}/`;
	return path.startsWith(href.endsWith('/') ? href : `${href}/`);
}

/**
 * The Library a title's page belongs to, as the Django sidebar marks it: a
 * movie page marks Movies, a show or its episode TV Shows, an album Music
 * (/details/<source>/<type>/..., /details/music/...). On Search it is the
 * searched type's Library, from the page's data (`screen.media_type`). Null elsewhere.
 */
export function sectionHref(pathname: string, base: string = BASE, data?: unknown): string | null {
	const details = `${base}/details/`;
	const [first, second] = pathname.slice(details.length).split('/');
	const type =
		pathname.replace(/\/$/, '') === `${base}/search`
			? (data as { screen?: { media_type?: unknown } } | undefined)?.screen?.media_type
			: pathname.startsWith(details) && (first === 'music' ? 'music' : second === 'comicissue' ? 'comic' : second);
	return typeof type === 'string' && type in MEDIA_ICONS ? libraryHref(type, base) : null;
}

/** Whether the Library is where the user is: a type's page, or a title or search that belongs to one. */
export function inLibrary(pathname: string, base: string = BASE, data?: unknown): boolean {
	return libraryTypeAt(pathname, base) !== null || sectionHref(pathname, base, data) !== null;
}

/**
 * Django pages with a web screen: a movie, show, manga, game, book, comic, comic issue
 * or board game (/details/<source>/<movie|tv|anime|...>/<id>/<title>[?season=N]), a show or
 * anime episode (.../<tv|anime>/<id>/<title>/season/<n>/episode/<n>), a person
 * (/person/<source>/<id>/<name>), a music artist
 * (/details/music/artist/<id>/<slug>), an album (.../artist/<id>/<slug>/album/<id>/<slug>)
 * and a podcast show (/details/<pocketcasts|gpodder|audiobookshelf>/podcast/<uuid>[/<title>]).
 */
const WEB_DETAIL = [
	// A title, maybe a season on screen, or a public list card's link (P4-P8).
	/^\/details\/[^/?#]+\/(?:movie|tv|anime|manga|game|book|comic|comicissue|boardgame)\/[^/?#]+\/[^/?#]+\/?(?:\?(?:season=\d+|public_view=1&public_list=[^&#]+))?$/,
	/^\/details\/[^/?#]+\/(?:tv|anime)\/[^/?#]+\/[^/?#]+\/season\/\d+\/episode\/\d+\/?$/,
	/^\/person\/[^/?#]+\/[^/?#]+\/[^/?#]+\/?$/,
	// A studio's page (P4-L3b).
	/^\/studio\/[^/?#]+\/[^/?#]+\/[^/?#]+\/?$/,
	// Music artists and albums, and podcast shows (P4-L2).
	/^\/details\/music\/artist\/\d+\/[^/?#]+\/?(?:album\/\d+\/[^/?#]+\/?)?$/,
	/^\/details\/(?:pocketcasts|gpodder|audiobookshelf)\/podcast\/[^/?#]+(?:\/[^/?#]+)?\/?$/,
	// A podcast show by its id (P4-P7): Statistics' link for a show with no uuid.
	/^\/podcast\/show\/\d+\/?$/,
	// History (P4-E), any of its filters.
	/^\/history\/?(\?|$)/,
	// Search (P4-M1).
	/^\/search\/?(\?|$)/,
	// Create Custom Entry (P4-M3a).
	/^\/create\/?$/,
	// Tags (P4-O1), either sort.
	/^\/tags\/?(\?|$)/,
	// Collection (P4-O2), any filter; not its actions (/collection/add/, /collection/<id>/...).
	/^\/collection\/?(\?|$)/,
	// Discover (P4-G), any type.
	/^\/discover\/?(\?|$)/,
	// A Discover row's See All page: /discover/<type>/<row>.
	/^\/discover\/[a-z]+\/[a-z_]+\/?$/,
	// Statistics (P4-H), any range, and its Monthly recap (P4-O3), any month.
	/^\/statistics\/?(\?|$)/,
	/^\/statistics\/recap\/?(\?|$)/,
	// The Lists index (P4-I1); a list's own page (/list/...) stays Django until I2.
	/^\/lists\/?(\?|$)/,
	// A list's page (P4-I2): /list/<id or custom URL>, not the actions beside it.
	/^\/list\/(?!(?:bulk-add|create|delete|edit|import-csv|share-view)(?:[/?#]|$))[^/?#]+\/?(?:\?.*)?$/,
	// A list's Add New Item and Add Recommendation pages (P4-M3b/c), any search.
	/^\/list\/\d+\/(?:add|recommend)\/?(?:\?.*)?$/,
	// A user's profile (P4-P3).
	/^\/user\/[^/?#]+\/?$/,
	// A tracked show's Episode ordering page (P4-P1), and Fix match (P4-P2), any search.
	/^\/matches\/\d+\/?(?:\?.*)?$/,
	/^\/tv\/\d+\/episode-ordering\/?$/,
	// The settings pages the web draws (P4-J1 to J3, K); Import and Integrations
	// with a panel open (?open=<tag>, ?onboarding=1 from guided setup, P4-P6).
	/^\/settings\/(?:account|appearance|notifications|sidebar|preferences|metadata|export|connected-apps|advanced|about|rss)\/?$/,
	/^\/settings\/(?:integrations|import)\/?(?:\?[^#]*)?$/,
	// First-run setup (P4-P6): each step, and resume or restart.
	/^\/setup(?:\/(?:services\/(?:\d+|summary)|connect|integrations|import-status|resume|restart))?\/?$/
];

/**
 * Where a title's or person's link opens (P4-C): movie, show, episode and
 * person pages open the web screen; other types keep their Django page.
 */
export function detailHref(href: string, base: string = BASE): string {
	return WEB_DETAIL.some((pattern) => pattern.test(href)) ? `${base}${href}` : href;
}
