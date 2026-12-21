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
		lastLibrary={data.lastLibrary}
	>
		{@render children()}
	</Shell>
{:else}
	<!-- Django's base_public.html: the name, Sign in back to this page, the
	     footer line; none of the app's nav, which is for an account. Inline
	     utilities, not a component: it ships with every page's layout. -->
	<div class="flex min-h-dvh flex-col">
		<!-- Header, page and footer share the pages' 1920px column and margins. -->
		<header class="border-b border-white/10">
			<div class="mx-auto flex h-16 max-w-[1920px] items-center justify-between px-4 md:px-8">
				<a class="ct-focus flex items-center gap-3 rounded-ct-sm text-[17px] font-bold" href={signIn}>
					<img src={logo} alt="" width="32" height="32" class="size-8 rounded-ct-sm" />
					{t.appName}
				</a>
				<a
					class="ct-focus rounded-ct-sm bg-accent px-4 py-2 text-sm font-semibold text-accent-contrast hover:brightness-110"
					href={signIn}
				>
					{t.signIn}
				</a>
			</div>
		</header>
		<div class="flex-1 pb-8">{@render children()}</div>
		<footer class="border-t border-white/10">
			<div class="mx-auto max-w-[1920px] space-y-1 px-4 py-5 text-xs text-muted md:px-8">
				<p>{t.publicFooter}</p>
				<p>
					{t.maintainedBy}
					{#if data.owner?.url}
						<a
							class="text-(--color-link) underline hover:text-(--color-link-hover)"
							href={data.owner.url}
							rel="noopener"
							target="_blank"
						>
							{data.owner.name || t.forkOwner}
						</a>
					{:else}
						{data.owner?.name || t.forkOwner}
					{/if}
				</p>
			</div>
		</footer>
	</div>
{/if}
