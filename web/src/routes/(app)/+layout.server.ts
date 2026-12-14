import { createApi } from '#lib/api/client.ts';
import type { LayoutServerLoad } from './$types';

// Django's URLs end in a slash; a page's own redirect to the address without
// it would come before the fallback to Django sees a form posted there (P5-C).
export const trailingSlash = 'ignore';

export const load: LayoutServerLoad = async ({ fetch, locals, url, depends }) => {
	// Saving Appearance invalidates this, so the shell redraws without a reload.
	depends('floppy:settings');
	// The Library switch (user/sidebar/ `library`). A failed call leaves the
	// Library empty; it never fails the page.
	let library: { media_type: string; label: string }[] = [];
	let sidebarStyle = 'attached';
	let floatingSidebar = 'hover';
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
		return { username: '', library, sidebarStyle, floatingSidebar, owner };
	}
	try {
		const { data } = await createApi(fetch, url.origin).GET('/api/v1/user/sidebar/');
		library = data?.library ?? [];
		sidebarStyle = data?.sidebar_style || sidebarStyle;
		floatingSidebar = data?.floating_sidebar || floatingSidebar;
	} catch {
		library = [];
	}
	return { username: locals.user?.username ?? '', library, sidebarStyle, floatingSidebar, owner: null };
};
