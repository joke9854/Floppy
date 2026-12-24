<script lang="ts">
	import { page } from '$app/state';
	import { BASE } from '#lib/paths.ts';
	import Button from '#lib/ui/Button.svelte';

	// SvelteKit's own words for a page that failed to load say nothing to the reader.
	const message = $derived(
		page.error?.message === 'Internal Error'
			? 'Floppy could not load this page. Check your connection, then try again.'
			: page.error?.message
	);

	// An in-app navigation to a page Django draws (v2 P5-D, djangoAnswers):
	// load it in full, which the server hands to Django.
	const toDjango = $derived(page.status === 409 && page.error?.django === true);
	$effect(() => {
		if (toDjango) location.replace(page.url.href);
	});
</script>

<svelte:head>
	<title>{page.status} · Floppy</title>
</svelte:head>

{#if !toDjango}
	<main class="flex min-h-dvh items-center justify-center px-5">
		<div class="ct-card w-full max-w-md rounded-ct-lg p-7 text-center">
			<p class="text-sm font-bold text-muted">{page.status}</p>
			<h1 class="mt-2 text-xl font-bold">
				{#if page.status === 404}
					This page does not exist.
				{:else if page.error?.settings}
					Provider not configured
				{:else}
					Something went wrong.
				{/if}
			</h1>
			{#if message && page.status !== 404}
				<p class="mt-3 text-muted">{message}</p>
			{/if}
			<div class="mt-6 flex justify-center gap-3">
				{#if page.error?.settings}
					<a
						href="{BASE}/settings/{page.error.settings}"
						class="ct-focus inline-flex h-11 items-center rounded-full bg-accent px-5 font-semibold text-accent-contrast hover:brightness-110"
					>
						Open Settings
					</a>
				{:else}
					<Button onclick={() => location.reload()}>Try again</Button>
				{/if}
				<a
					href="{BASE}/"
					class="ct-focus inline-flex h-11 items-center rounded-full px-5 font-semibold text-muted hover:text-text"
				>
					Home page
				</a>
			</div>
		</div>
	</main>
{/if}
