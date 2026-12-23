import { createApi } from '#lib/api/client.ts';
import { LAST_LIBRARY_COOKIE } from '#lib/shell/nav.ts';
import type { StatusIconStyle } from '#lib/media/status.ts';
import type { LayoutServerLoad } from './$types';

// Django's URLs end in a slash; a page's own redirect to the address without
// it would come before the fallback to Django sees a form posted there (P5-C).
export const trailingSlash = 'ignore';

export const load: LayoutServerLoad = async ({ fetch, locals, url, cookies, depends }) => {
	// Saving Appearance invalidates this, so the shell redraws without a reload.
	depends('floppy:settings');
	// The Library switch (user/sidebar/ `library`). A failed call leaves the
	// Library empty; it never fails the page.
	let library: { media_type: string; label: string }[] = [];
	let sidebarStyle = 'attached';
	let floatingSidebar = 'hover';
	// Posters across on phones, for the Library's and a list's grid.
	let mobileGrid = 'compact';
	// How a poster shows its status, and whether it shows progress (StatusChip).
	let statusIcon: StatusIconStyle = 'pill';
	let progressBar = true;
	const lastLibrary = cookies.get(LAST_LIBRARY_COOKIE) ?? '';
	// A signed-out visitor (a profile, a public list: P4-P3, P4-P4) has no
	// sidebar; the footer names the fork's owner, as base_public.html does.
	if (!locals.user) {
		let owner = { name: '', url: '' };
		try {
			const { data } = await createApi(fetch, url.origin).GET('/api/v1/public/footer/');
			owner = { name: data?.fork_owner_name ?? '', url: data?.fork_owner_url ?? '' };
		} catch {
			// Without it the footer says "the fork owner".
		}
		return {
			username: '',
			library,
			sidebarStyle,
			floatingSidebar,
			mobileGrid,
			statusIcon,
			progressBar,
			lastLibrary,
			owner
		};
	}
	try {
		const { data } = await createApi(fetch, url.origin).GET('/api/v1/user/sidebar/');
		library = data?.library ?? [];
		sidebarStyle = data?.sidebar_style || sidebarStyle;
		floatingSidebar = data?.floating_sidebar || floatingSidebar;
		mobileGrid = data?.mobile_grid_layout || mobileGrid;
		statusIcon = (data?.status_icon_style as StatusIconStyle) || statusIcon;
		progressBar = data?.progress_bar ?? progressBar;
	} catch {
		library = [];
	}
	return {
		username: locals.user?.username ?? '',
		library,
		sidebarStyle,
		floatingSidebar,
		mobileGrid,
		statusIcon,
		progressBar,
		lastLibrary,
		owner: null
	};
};
