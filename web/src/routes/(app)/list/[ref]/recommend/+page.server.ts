import { loadListSearch } from '#lib/listsearch/load.ts';
import type { PageServerLoad } from './$types';

// The Django Add Recommendation page and its search (v2 P4-M3c).
export const load: PageServerLoad = ({ fetch, params, url }) => loadListSearch(fetch, url, params.ref, 'recommend');
