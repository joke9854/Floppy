<script lang="ts">
	import { page } from '$app/state';
	import logo from '#lib/assets/floppy-logo.png';
	import { BASE } from '#lib/paths.ts';
	import Shell from '#lib/shell/Shell.svelte';
	import { t } from '#lib/strings.ts';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	// Signed out, only a profile or a public list gets here (hooks.server.ts, P4-P3/P4).
	const signIn = $derived(`${BASE}/login?next=${encodeURIComponent(page.url.pathname + page.url.search)}`);
</script>

{#if data.username}
	<Shell
		username={data.username}
		library={data.library}
		sidebarStyle={data.sidebarStyle}
		floatingSidebar={data.floatingSidebar}
	>
		{@render children()}
	</Shell>
{:else}
	<!-- Django's base_public.html: the name, Sign in back to this page, the
	     footer line; none of the app's nav, which is for an account. Inline
	     utilities, not a component: it ships with every page's layout. -->
	<div class="flex min-h-dvh flex-col">
		<header class="flex h-16 items-center justify-between border-b border-white/10 px-5">
			<a class="ct-focus flex items-center gap-3 rounded-ct-sm text-[17px] font-bold" href={signIn}>
				<img src={logo} alt="" width="32" height="32" class="size-8 rounded-ct-sm" />
				{t.appName}
			</a>
			<a class="ct-focus rounded-ct-sm bg-indigo-600 px-4 py-2 text-sm font-semibold text-white" href={signIn}>
				{t.signIn}
			</a>
		</header>
		<div class="flex-1 pb-8">{@render children()}</div>
		<footer class="border-t border-white/10 p-5 text-xs text-muted">{t.publicFooter}</footer>
	</div>
{/if}
