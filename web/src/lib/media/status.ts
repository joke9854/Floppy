/** How a title's status shows on its poster, as chosen in Appearance. */
export type StatusIconStyle = 'pill' | 'tab' | 'line' | 'top_tab';

/**
 * A tracking status as the posters draw it: the slug its colour goes by and
 * its solid icon, one 24x24 path. A `stroked` icon is a heavy line, the others
 * are filled.
 */
export interface StatusLook {
	slug: string;
	path: string;
	stroked?: boolean;
}

export const STATUS_LOOKS: Record<string, StatusLook> = {
	Completed: { slug: 'completed', path: 'M4.5 12.8l5 5L19.5 7', stroked: true },
	'In progress': {
		slug: 'in-progress',
		path: 'M7 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 7 19z'
	},
	Paused: {
		slug: 'paused',
		path: 'M6.1 3.5h2.8a1.6 1.6 0 0 1 1.6 1.6v13.8a1.6 1.6 0 0 1-1.6 1.6H6.1a1.6 1.6 0 0 1-1.6-1.6V5.1a1.6 1.6 0 0 1 1.6-1.6zm9 0h2.8a1.6 1.6 0 0 1 1.6 1.6v13.8a1.6 1.6 0 0 1-1.6 1.6h-2.8a1.6 1.6 0 0 1-1.6-1.6V5.1a1.6 1.6 0 0 1 1.6-1.6z'
	},
	Planning: {
		slug: 'planning',
		path: 'M17 3a2 2 0 0 1 2 2v15a1 1 0 0 1-1.496.868l-4.512-2.578a2 2 0 0 0-1.984 0l-4.512 2.578A1 1 0 0 1 5 20V5a2 2 0 0 1 2-2z'
	},
	Dropped: { slug: 'dropped', path: 'M6 6l12 12M18 6L6 18', stroked: true }
};
