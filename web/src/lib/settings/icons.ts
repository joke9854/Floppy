import type { Component } from 'svelte';
import User from '@lucide/svelte/icons/user';
import Eye from '@lucide/svelte/icons/eye';
import Bell from '@lucide/svelte/icons/bell';
import BookOpen from '@lucide/svelte/icons/book-open';
import Link from '@lucide/svelte/icons/link';
import Tag from '@lucide/svelte/icons/tag';
import SlidersVertical from '@lucide/svelte/icons/sliders-vertical';
import FileInput from '@lucide/svelte/icons/file-input';
import FileOutput from '@lucide/svelte/icons/file-output';
import CircleCheck from '@lucide/svelte/icons/circle-check';
import Settings from '@lucide/svelte/icons/settings';
import Info from '@lucide/svelte/icons/info';
import Rss from '@lucide/svelte/icons/rss';

/** Each settings page's icon, as the Django nav draws it (settings_nav.html). */
export const SETTINGS_ICONS: Record<string, Component> = {
	account: User,
	appearance: Eye,
	notifications: Bell,
	sidebar: BookOpen,
	integrations: Link,
	metadata: Tag,
	preferences: SlidersVertical,
	import: FileInput,
	export: FileOutput,
	'connected-apps': CircleCheck,
	advanced: Settings,
	about: Info,
	rss: Rss
};
