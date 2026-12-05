<script lang="ts">
	import './art.css';
	import Music from '@lucide/svelte/icons/music';
	import { MEDIA_ICONS } from '#lib/shell/nav.ts';

	/** Art that is missing or did not load: its type's icon (a note for music) on the old placeholder's panel. */
	let { type, label = '' }: { type: string; label?: string } = $props();
	const Icon = $derived(type === 'music' ? Music : (MEDIA_ICONS[type] ?? MEDIA_ICONS.movie));
</script>

<span class="ct-art-blank" role={label ? 'img' : undefined} aria-label={label || undefined}>
	<Icon class="ct-art-blank__icon" aria-hidden="true" />
</span>
