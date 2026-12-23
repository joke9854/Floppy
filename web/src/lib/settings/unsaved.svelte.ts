/**
 * Which settings on the page were changed and not saved. Each form registers
 * its own check while it is on screen; LeaveGuard asks before they are lost.
 */
const checks = new Set<() => boolean>();

/** Count a form as unsaved while `changed` says so. Call it while a component is set up. */
export function trackUnsaved(changed: () => boolean) {
	$effect(() => {
		checks.add(changed);
		return () => {
			checks.delete(changed);
		};
	});
}

/** Track a form by its values: `dirty` until the values sent by the last save match. */
export function trackEdits(read: () => unknown) {
	const now = () => JSON.stringify(read());
	let saved = $state(now());
	trackUnsaved(() => now() !== saved);
	return {
		get dirty() {
			return now() !== saved;
		},
		/** Call before posting; run the answer once the post is saved. */
		sending() {
			const sent = now();
			return () => {
				saved = sent;
			};
		}
	};
}

export const hasUnsaved = () => [...checks].some((changed) => changed());
