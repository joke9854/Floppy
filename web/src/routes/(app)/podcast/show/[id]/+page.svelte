<script lang="ts">
	import PodcastPage from '../../../details/[source]/podcast/[id]/[[title]]/+page.svelte';
	import type { PageProps } from './$types';

	/** A podcast show by its id (P4-P7): the podcast page, its reads by id. */
	let { data, params, form }: PageProps = $props();
</script>

<PodcastPage {data} {form} params={{ source: data.screen.show.source, id: params.id, title: undefined }} />
