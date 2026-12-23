/** Settings (P4-J), worded as the Django pages (users/*.html). */
export const st = {
	settings: 'Settings',
	sections: 'Settings sections',
	saved: 'Saved.',
	failed: 'That did not work. Try again.',
	unsaved: 'Unsaved changes',
	saveToApply: 'Save to apply them.',
	leaveTitle: 'Leave without saving?',
	leaveText: 'Your changes on this page are not saved yet and will be lost.',
	discard: 'Discard changes',
	keepEditing: 'Keep editing',
	demo: 'This section is view-only for demo accounts.',

	// Account (account.html)
	profile: 'Profile information',
	username: 'Username',
	saveChanges: 'Save changes',
	usernameSaved: 'Username updated.',
	changePassword: 'Change password',
	currentPassword: 'Current password',
	newPassword: 'New password',
	confirmPassword: 'Confirm new password',
	updatePassword: 'Update password',
	passwordSaved: 'Password updated.',
	recovery: 'Account recovery & authenticator',
	recoveryNote:
		'Floppy cannot send password reset emails or text messages. Authenticator codes, recovery codes, or an admin password reset in the container terminal are the only recovery options.',
	authenticatorOn: 'Authenticator app is enabled.',
	authenticatorOff: 'Authenticator app is not set up.',
	unusedCodes: 'Unused recovery codes:',
	manageAuthenticator: 'Manage authenticator and recovery codes',
	scanStep:
		'1) Scan this QR code with your authenticator app (recommended). If scanning is unavailable, enter the secret manually.',
	manualSecret: 'Manual entry secret:',
	verifyStep: '2) Verify with a 6-digit code to activate authenticator login recovery.',
	qrAlt: 'Authenticator setup QR code',
	authenticatorCode: 'Authenticator code',
	verifyAuthenticator: 'Verify authenticator',
	authenticatorManage:
		'Manage your current authenticator setup here. Add a new authenticator app to replace the active one, or deactivate authenticator access for this account.',
	addAuthenticator: 'Add new authenticator app',
	deactivateAuthenticator: 'Deactivate authenticator',
	authenticatorEnabled: 'Authenticator app enabled. Save your recovery codes now.',
	authenticatorDeactivated: 'Authenticator app deactivated.',
	saveCodes: 'Save these recovery codes now. They are shown only once.',
	regenerateCodes: 'Regenerate recovery codes',
	codesRegenerated: 'Recovery codes regenerated. Store them securely now.',
	showPassword: 'Show password',
	hidePassword: 'Hide password',
	thirdParty: 'Third-Party connections',
	thirdPartyNote: 'Manage your connected third-party accounts for easier sign-in.',
	manageConnections: 'Manage account connections',

	// Appearance (appearance.html)
	sidebar: 'Sidebar',
	sidebarNote: 'Floating applies on screens 1024 px and wider; phones always use the bottom tab bar.',
	floating: 'Floating behaviour',
	cards: 'Cards',
	cardsNote: 'How titles look on Home, in the Library and in your lists.',
	appearance: 'Appearance',
	saveAppearance: 'Save appearance',
	appearanceSaved: 'Appearance updated.',

	// Notifications (notifications.html)
	notifications: 'Notifications',
	notificationsNote: 'Configure how you want to receive notifications about your media.',
	appriseUrls: 'Apprise URLs',
	appriseHelp: 'Enter one URL per line, for example discord://webhook_id/webhook_token or notifiarr://api_key.',
	appriseMore:
		'Apprise supports many platforms, including Discord, Notifiarr, Telegram, Slack, Email, Pushover and ntfy.',
	appriseEach: 'Enter each Apprise URL on a separate line to send notifications to multiple services.',
	apprisePlaceholder: 'discord://webhook_id/webhook_token\ntgram://bot_token/chat_id\nnotifiarr://api_key/#channel_id',
	notificationSettings: 'Notification settings',
	dailyDigest: 'Enable daily digest',
	dailyDigestNote: 'Receive a single notification each day with all media scheduled to release that day',
	releases: 'Receive notifications for recently released media',
	releasesNote: 'Get notified when new episodes, chapters, or other media are released',
	premieres: 'Enable premiere digest',
	premieresNote: 'Receive a weekly digest of new show and season premieres',
	testNotifications: 'Test notifications',
	testSent: 'Test notification sent.',
	saveSettings: 'Save settings',
	notificationsSaved: 'Notification settings updated.',
	excluded: 'Excluded media items',
	excludedNote: 'You get no notifications about these titles.',
	searchExclude: 'Search for media to exclude...',
	exclude: 'Exclude',
	include: 'Remove from exclusions',
	noMatches: 'No matching items found',
	currentlyExcluded: 'Currently excluded',
	noneExcluded: 'No media items excluded yet',
	rssFeeds: 'RSS feeds for Discover rows',

	// Media types (sidebar.html)
	touchScreens: 'Touch screens',
	hideOverlay: 'Hide hover overlay on touch devices',
	hideOverlayNote:
		'Hide the media card hover overlay with action buttons on touch devices for a cleaner mobile experience. On desktop, the overlay will still appear when you hover your mouse over media cards.',
	mediaTypes: 'Media types',
	mediaTypesHelp:
		'Control which media types are visible throughout the app (sidebar, search, calendar, notifications). Drag the tiles, or use their arrows, to set the sidebar order.',
	moveUp: 'Move up',
	moveDown: 'Move down',
	moveEarlier: 'Move earlier',
	moveLater: 'Move later',
	dragToReorder: 'Drag to reorder',
	savePreferences: 'Save preferences',
	mediaTypesSaved: 'Settings updated.',
	noChanges: 'No changes to save.',

	// About (about.html)
	about: 'About Floppy',
	description: 'Description',
	descriptionBody:
		'Floppy is an open-source, self-hosted media tracker and personal diary. Track, rate, and organize movies, shows, video games, books, music, podcasts, anime, comics, and more in one unified place.',
	install: 'Install Floppy',
	installNote:
		'Floppy is an installable PWA. Add it to your Home Screen to launch it like an app directly from your browser.',
	installSteps:
		'On iPhone and iPad: Share, then Add to Home Screen. On Android: the browser menu, then Install app. On a computer: the install icon in the address bar.',
	installPhone: 'Installing on a phone instead? The',
	installGuide: 'installation guide',
	installPhoneEnd: 'has the iOS and Android steps.',
	installNoControl:
		'No install control anywhere? Serve the instance over HTTPS and open it in a full browser rather than an in-app one. Tracking still needs a connection to your Floppy server.',
	installGuideUrl: 'https://github.com/dannyvfilms/Floppy/wiki/2.-User-Guide#installing-floppy-on-your-phone',
	commit: 'Commit:',
	resources: 'Project resources',
	specs: 'Developer & API specifications',
	open: 'Open',
	download: 'Download',
	license: 'License & legal',
	licenseBody: 'Floppy is licensed under the GNU Affero General Public License v3.0 (AGPL-3.0).',
	viewLicense: 'View license',
	version: 'Version:',
	newTab: '(opens in a new tab)'
};

/** About's links (about.html), in the page's order. */
export const ABOUT_RESOURCES = [
	{
		name: 'Upstream website',
		purpose: "Floppy's official site: guides and release announcements for upstream Floppy",
		href: 'https://dannyvfilms.github.io/floppy/',
		action: 'Visit site'
	},
	{
		name: 'Source code',
		purpose: "This edition's GitHub repository: the CineTrack sync API, pull requests and history",
		href: 'https://github.com/joke9854/Floppy',
		action: 'GitHub'
	},
	{
		name: 'Upstream documentation',
		purpose: "Floppy's wiki: container deployment, reverse proxy setup, and guides",
		href: 'https://github.com/dannyvfilms/Floppy/wiki',
		action: 'Open wiki'
	},
	{
		name: 'Bug reports',
		purpose: 'Report bugs in this edition, submit sanitized logs, and request features',
		href: 'https://github.com/joke9854/Floppy/issues',
		action: 'Issues'
	},
	{
		name: 'Upstream Discord',
		purpose: "Floppy's community: homelab users, setups, and live help",
		href: 'https://discord.gg/uFgha7Kb6n',
		action: 'Join Discord'
	}
];
