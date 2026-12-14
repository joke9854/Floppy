// The web app's worker while it lived under /next/ (v2 P3-D to P5-C). Since
// the cutover (P5-D) the app serves the root with its own worker, and nginx
// sends /next/ addresses there. This replacement removes the old
// registration: it installs, unregisters itself and reloads the tabs it
// controlled, which then load from the root.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => {
	event.waitUntil(
		self.registration
			.unregister()
			.then(() => self.clients.matchAll({ type: 'window' }))
			.then((tabs) => Promise.all(tabs.map((tab) => tab.navigate(tab.url))))
	);
});
