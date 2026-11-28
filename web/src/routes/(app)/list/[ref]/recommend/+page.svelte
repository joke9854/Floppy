<script lang="ts">
	import ListSearchPage from '#lib/listsearch/ListSearchPage.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<ListSearchPage screen={data.screen} />
