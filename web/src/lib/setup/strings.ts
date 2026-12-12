/** First-run setup's text (P4-P6), as users/onboarding/*.html words it. */
export const su = {
	title: 'Set up Floppy',
	continue: 'Continue',
	next: 'Next',
	mediaTitle: 'What do you want to track?',
	mediaIntro:
		'Pick the kinds of media you want Floppy to track. This controls what shows up in your sidebar and search, and which services we’ll offer to connect next.',
	mediaNote: 'You can change this anytime from Settings, and nothing you skip here is lost.',
	chooseLater: 'I’ll choose later',
	finishLater: 'Save & finish later',
	dragToReorder: 'Drag to reorder',
	moveUp: 'Move up',
	moveDown: 'Move down',
	servicesStep: (n: number, total: number) => `Step ${n} of ${total}`,
	servicesTitle: (label: string) => `Do you use any of these apps for ${label.toLowerCase()}?`,
	servicesIntro: 'Pick any that apply — we’ll walk you through connecting them next. Skip this if you don’t use any.',
	servicesNone: (label: string) =>
		`No dedicated services yet for ${label.toLowerCase()} — you can always bring in existing data with a backup/CSV import later.`,
	servicesShared: 'Shared services stay selected across media types.',
	summaryTitle: (count: number) => `Tracking ${count} ${count === 1 ? 'media type' : 'media types'}`,
	summaryIntro:
		'Next we can walk you through connecting the services you picked, one at a time, and kick off an initial import.',
	summaryNone:
		'You didn’t pick any services to connect — that’s fine, you can add them anytime from Settings > Import.',
	summaryLaterNote: 'You can always finish this later from Settings > Import.',
	setUpNow: 'Set up now',
	setUpLater: 'Set up later',
	connectTitle: 'Connect your services',
	connectSource: (name: string) => `Connect ${name}`,
	remaining: (count: number) => (count === 1 ? '1 service left' : `${count} services left`),
	connectIntro:
		'Connecting opens the normal Import setup for this service in a focused view. Finish there and you’ll come right back here for the next one.',
	connectKind: {
		oauth: 'Connect with your account (OAuth).',
		api_key: 'Requires an API key.',
		host_url: 'Requires your server URL and an API key.',
		credentials: 'Requires your account credentials.',
		upload: 'Requires uploading an export file.'
	} as Record<string, string>,
	skipNote: 'Don’t have it handy? Skip it — you can always connect it later from Settings > Import.',
	skipForNow: 'Skip for now',
	integrationTitle: 'Turn on scrobbling',
	integrationIntro: (name: string) => `You imported ${name}. Set up a webhook so new plays are tracked as they happen.`,
	integrationNote: 'This depends on where your library actually lives, so it’s a separate, optional step.',
	integrationOpen: (name: string) => `Set up ${name} scrobbling`,
	integrationSkipNote: 'Don’t need it? Skip it — you can always set it up later from Settings > Integrations.',
	importTitle: 'You’re all set',
	importIntro:
		'Your connected services are queued to import. This can take a few minutes depending on how much history they have.',
	importNone: 'No services connected yet — you can connect one anytime from Settings > Import.',
	importNote: 'You can check progress and history anytime from Settings > Import.',
	importState: {
		queued: 'Queued',
		importing: 'Importing…',
		done: 'Done',
		failed: 'Failed',
		cancelled: 'Cancelled'
	} as Record<string, string>,
	failed: 'That did not save. Try again in a moment.'
};
