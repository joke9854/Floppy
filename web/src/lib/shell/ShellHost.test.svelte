<script lang="ts">
	import Shell from './Shell.svelte';
	import type { LibraryType } from './nav.ts';

	let {
		library,
		sidebarStyle,
		floatingSidebar,
		lastLibrary
	}: {
		library: LibraryType[];
		sidebarStyle?: string;
		floatingSidebar?: string;
		lastLibrary?: string;
	} = $props();
</script>

<Shell username="reader" {library} {sidebarStyle} {floatingSidebar} {lastLibrary}>
	<p data-testid="content">Page content</p>
</Shell>
