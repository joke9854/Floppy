import { redirect } from '@sveltejs/kit';
import { BASE } from '#lib/paths.ts';
import type { RequestHandler } from './$types';

/** Settings has no page of its own: its address opens the first one. */
export const GET: RequestHandler = () => redirect(307, `${BASE}/settings/account`);
