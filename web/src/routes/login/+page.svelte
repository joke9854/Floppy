<script lang="ts">
	import { goto } from '$app/navigation';
	import Entrance from '#lib/auth/Entrance.svelte';
	import Field from '#lib/auth/Field.svelte';
	import Notice from '#lib/auth/Notice.svelte';
	import Providers from '#lib/auth/Providers.svelte';
	import { hasHeadlessCode } from '#lib/auth/screen.ts';
	import { isDjangoReturn } from '#lib/auth/returns.ts';
	import { at } from '#lib/auth/strings.ts';
	import Submit from '#lib/auth/Submit.svelte';
	import { djangoWrite } from '#lib/csrf.ts';
	import { BASE } from '#lib/paths.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	let username = $state('');
	let password = $state('');
	let message = $state('');
	let busy = $state(false);
	// The form signs in with a script. Until it has loaded, the button stays
	// off: a native submit would only reach the no-script fallback.
	let ready = $state(false);
	$effect(() => {
		ready = true;
	});

	const screen = $derived(data.screen);
	const firstRun = $derived(!!screen?.first_run && !!screen.signup_open);
	const passwordForm = $derived(!screen?.social_only);
	const signupHref = $derived(`${BASE}/signup?next=${encodeURIComponent(data.next)}`);

	async function problem(response: Response): Promise<string> {
		if (response.status === 429) return at.tooMany;
		// 401 after the right password: the account is inactive (allauth's account_inactive).
		if (response.status === 401) return at.inactive;
		if (response.status !== 400) return at.signInFailed;
		// Locked after several wrong passwords: even the right one answers this for a while.
		const body = await response.json().catch(() => null);
		return hasHeadlessCode(body, 'too_many_login_attempts') ? at.tooMany : at.wrongPassword;
	}

	/** allauth headless sign-in, from the browser, so Django sets the session cookie itself. */
	async function signIn(event: SubmitEvent) {
		event.preventDefault();
		if (busy) return;
		busy = true;
		message = '';
		try {
			const response = await djangoWrite('/_allauth/browser/v1/auth/login', 'POST', {
				username,
				password
			});
			if (response.ok) {
				// An app's OAuth page is Django's: load it, the router has no such route.
				if (isDjangoReturn(data.next)) location.assign(data.next);
				else await goto(data.next, { invalidateAll: true });
				return;
			}
			message = await problem(response);
		} catch {
			message = at.noServer;
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head>
	<title>Sign in · Floppy</title>
</svelte:head>

<Entrance
	title={firstRun ? at.welcomeTitle : at.signInTitle}
	sub={firstRun ? at.welcomeSub : at.signInSub}
	posters={screen?.posters}
>
	{#if message}
		<Notice tone="error">{message}</Notice>
	{:else if data.recovered}
		<Notice tone="success">{at.recovered}</Notice>
	{/if}
	{#if passwordForm}
		<!-- method="post": a submit before the script loads never puts the
		     password in a URL; the no-script fallback is the Django sign-in. -->
		<form method="post" onsubmit={signIn}>
			<div class="ct-entrance-fields">
				<Field
					label={at.username}
					placeholder={at.usernameHint}
					name="username"
					autocomplete="username"
					required
					bind:value={username}
				/>
				<Field
					label={at.password}
					placeholder={at.passwordHint}
					name="password"
					type="password"
					autocomplete="current-password"
					required
					bind:value={password}
				/>
			</div>
			<Submit label={at.signIn} busyLabel={at.signingIn} {busy} disabled={busy || !ready} />
		</form>
	{/if}
	<!-- After signing out, SSO does not sign straight back in. -->
	<Providers
		providers={screen?.providers ?? []}
		next={data.next}
		divider={passwordForm}
		redirect={!!screen?.redirect_to_sso && !data.loggedOut}
	/>
	{#if passwordForm}
		<div class="ct-entrance-links">
			<p><a class="ct-focus" href="{BASE}/recover">{at.forgotPassword}</a></p>
			{#if screen?.signup_open}
				<p>
					{screen.first_run ? at.noAccountYet : at.needAccount}
					<a class="ct-focus" href={signupHref}>{screen.first_run ? at.createYourAccount : at.registerNow}</a>
				</p>
			{/if}
		</div>
	{/if}
</Entrance>
