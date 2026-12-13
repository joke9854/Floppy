<script lang="ts">
	import { goto } from '$app/navigation';
	import { isDjangoReturn } from '#lib/auth/returns.ts';
	import Entrance from '#lib/auth/Entrance.svelte';
	import Field from '#lib/auth/Field.svelte';
	import Notice from '#lib/auth/Notice.svelte';
	import Providers from '#lib/auth/Providers.svelte';
	import { headlessErrors } from '#lib/auth/screen.ts';
	import { at } from '#lib/auth/strings.ts';
	import Submit from '#lib/auth/Submit.svelte';
	import { djangoWrite } from '#lib/csrf.ts';
	import { BASE } from '#lib/paths.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	let username = $state('');
	let password = $state('');
	let password2 = $state('');
	let errors = $state<Record<string, string>>({});
	// The button that was pressed, while its request runs.
	let busy = $state<'' | 'account' | 'authenticator'>('');
	let ready = $state(false);
	let closed = $state(false);
	$effect(() => {
		ready = true;
	});

	const screen = $derived(data.screen);
	const providers = $derived(screen?.providers ?? []);
	const socialOnly = $derived(!!screen?.social_only);
	// Sign-up is closed unless REGISTRATION or the first account (the adapter); unknown: try.
	const open = $derived(!closed && screen?.signup_open !== false && (!socialOnly || providers.length > 0));
	const sub = $derived(
		!open ? '' : socialOnly ? at.socialSignUpSub : screen?.first_run ? at.firstAccountSub : at.signUpSub
	);

	/** allauth headless sign-up (Django's CustomSignupForm rules); the new account is signed in. */
	async function signUp(event: SubmitEvent) {
		event.preventDefault();
		if (busy) return;
		errors = {};
		if (password !== password2) {
			errors = { password2: at.passwordsDiffer };
			return;
		}
		const authenticator = (event.submitter as HTMLButtonElement | null)?.value === 'authenticator';
		busy = authenticator ? 'authenticator' : 'account';
		try {
			const response = await djangoWrite('/_allauth/browser/v1/auth/signup', 'POST', { username, password });
			if (response.ok) {
				// Signing up from an app's sign-in (CineTrack's /o/authorize/) goes
				// back there; otherwise a new account starts in guided setup, or where
				// the authenticator is set up, as Django's two sign-up buttons do (P4-P6).
				if (!authenticator && isDjangoReturn(data.next)) {
					location.assign(data.next);
					return;
				}
				await goto(`${BASE}${authenticator ? '/settings/account#authenticator' : '/setup'}`, { invalidateAll: true });
				return;
			}
			if (response.status === 403) {
				closed = true;
				return;
			}
			const found = response.status === 400 ? headlessErrors(await response.json()) : {};
			errors = Object.keys(found).length ? found : { '': response.status === 429 ? at.tooMany : at.signUpFailed };
		} catch {
			errors = { '': at.noServer };
		} finally {
			busy = '';
		}
	}
</script>

<svelte:head>
	<title>Create your account · Floppy</title>
</svelte:head>

<Entrance title={screen?.first_run && open ? at.welcomeTitle : at.signUpTitle} {sub} posters={screen?.posters}>
	{#if !open}
		<Notice tone="error">{at.signUpClosed}</Notice>
	{:else if errors['']}
		<Notice tone="error">{errors['']}</Notice>
	{/if}
	{#if open && !socialOnly}
		<form method="post" onsubmit={signUp}>
			<div class="ct-entrance-fields">
				<Field
					label={at.username}
					placeholder={at.newUsernameHint}
					name="username"
					autocomplete="username"
					required
					error={errors.username}
					bind:value={username}
				/>
				<Field
					label={at.password}
					placeholder={at.newPasswordHint}
					name="password"
					type="password"
					autocomplete="new-password"
					required
					error={errors.password}
					bind:value={password}
				/>
				<Field
					label={at.confirmPassword}
					placeholder={at.confirmPasswordHint}
					name="password2"
					type="password"
					autocomplete="new-password"
					required
					error={errors.password2}
					bind:value={password2}
				/>
			</div>
			<Notice tone="warning">{at.authenticatorWarning}</Notice>
			<div class="ct-entrance-buttons">
				<Submit label={at.signUp} busyLabel={at.signingUp} busy={busy === 'account'} disabled={!!busy || !ready} />
				<Submit
					quiet
					value="authenticator"
					label={at.signUpWithAuthenticator}
					busyLabel={at.signingUp}
					busy={busy === 'authenticator'}
					disabled={!!busy || !ready}
				/>
			</div>
		</form>
	{/if}
	{#if open}
		<Providers {providers} next={data.next} divider={!socialOnly} />
	{/if}
	<div class="ct-entrance-links">
		<p>
			{at.haveAccount}
			<a class="ct-focus" href="{BASE}/login?next={encodeURIComponent(data.next)}">{at.signIn}</a>
		</p>
	</div>
</Entrance>
