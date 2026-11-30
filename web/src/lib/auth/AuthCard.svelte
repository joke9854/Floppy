<script lang="ts">
	import type { Snippet } from 'svelte';
	import logo from '#lib/assets/floppy-logo.png';
	import { t } from '#lib/strings.ts';

	/** The signed-out account pages' card (allauth's entrance layout): name, heading, the form. */
	let { title, sub = '', children }: { title: string; sub?: string; children: Snippet } = $props();
</script>

<main class="flex min-h-dvh items-center justify-center px-5 py-10">
	<div class="ct-card w-full max-w-sm rounded-ct-lg p-7">
		<div class="flex items-center gap-3">
			<img src={logo} alt="" width="40" height="40" class="size-10 rounded-ct-sm" />
			<span class="text-lg font-bold">{t.appName}</span>
		</div>
		<h1 class="mt-6 text-2xl font-bold tracking-tight">{title}</h1>
		{#if sub}<p class="mt-1 text-sm text-muted">{sub}</p>{/if}
		{@render children()}
	</div>
</main>
