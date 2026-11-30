<script lang="ts">
	import { goto } from '$app/navigation';
	import AuthCard from '#lib/auth/AuthCard.svelte';
	import { providerAction } from '#lib/auth/screen.ts';
	import { at } from '#lib/auth/strings.ts';
	import { csrfToken, djangoWrite } from '#lib/csrf.ts';
	import { BASE } from '#lib/paths.ts';
	import Button from '#lib/ui/Button.svelte';
	import TextField from '#lib/ui/TextField.svelte';
	import { t } from '#lib/strings.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	let username = $state('');
	let password = $state('');
	let message = $state('');
	let busy = $state(false);
	// The form signs in with a script. Until it has loaded, the button stays
	// off: a native submit would only reach the no-script fallback.
	let ready = $state(false);
	// The CSRF token the SSO forms post to Django (socialaccount's provider list).
	let csrf = $state('');

	const screen = $derived(data.screen);
	const firstRun = $derived(!!screen?.first_run && !!screen.signup_open);
	const providers = $derived(screen?.providers ?? []);
	const passwordForm = $derived(!screen?.social_only);
	const signupHref = $derived(`${BASE}/signup?next=${encodeURIComponent(data.next)}`);

	$effect(() => {
		ready = true;
		if (!providers.length) return;
		csrfToken()
			.then((token) => {
				csrf = token;
			})
			.catch(() => {});
	});

	// REDIRECT_LOGIN_TO_SSO with one provider: straight to it, not after signing out.
	$effect(() => {
		if (csrf && screen?.redirect_to_sso && providers.length === 1 && !data.loggedOut) {
			document.querySelector<HTMLFormElement>('form[data-sso]')?.submit();
		}
	});

	/** allauth headless sign-in, from the browser, so Django sets the session cookie itself. */
	async function signIn(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		message = '';
		try {
			const response = await djangoWrite('/_allauth/browser/v1/auth/login', 'POST', {
				username,
				password
			});
			if (response.ok) {
				await goto(data.next, { invalidateAll: true });
				return;
			}
			// 401 after the right password: the account is inactive (allauth's account_inactive).
			message =
				response.status === 429
					? at.tooMany
					: response.status === 400
						? at.wrongPassword
						: response.status === 401
							? at.inactive
							: at.signInFailed;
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

<AuthCard
	title={firstRun ? at.welcomeTitle : at.signInTitle}
	sub={firstRun ? at.welcomeSub : screen ? at.signInSub : ''}
>
	{#if data.recovered}
		<p role="status" class="mt-4 text-sm text-emerald-300">{at.recovered}</p>
	{/if}
	{#if passwordForm}
		<!-- method="post": a submit before the script loads never puts the
		     password in a URL; the no-script fallback is the Django sign-in. -->
		<form class="mt-6 flex flex-col gap-4" method="post" onsubmit={signIn}>
			<TextField label={at.username} name="username" autocomplete="username" required bind:value={username} />
			<TextField
				label={at.password}
				name="password"
				type="password"
				autocomplete="current-password"
				required
				bind:value={password}
			/>
			{#if message}
				<p role="alert" class="text-sm text-error">{message}</p>
			{/if}
			<Button variant="primary" type="submit" disabled={busy || !ready} class="mt-2 w-full">{t.signIn}</Button>
		</form>
	{/if}
	{#if providers.length}
		<div class="mt-6 flex flex-col gap-3">
			{#if passwordForm}<p class="text-center text-xs text-muted">{at.orContinueWith}</p>{/if}
			{#each providers as provider (provider.id)}
				<!-- Django's provider sign-in; its callback comes back to `next`. -->
				<form method="post" action={providerAction(provider, data.next)} data-sso>
					<input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
					<Button variant="secondary" type="submit" disabled={!csrf} class="w-full">
						{at.continueWith(provider.name)}
					</Button>
				</form>
			{/each}
		</div>
	{/if}
	{#if passwordForm}
		<div class="mt-6 flex flex-col gap-2 text-sm text-muted">
			<a class="text-link underline-offset-2 hover:text-link-hover hover:underline" href="{BASE}/recover">
				{at.forgotPassword}
			</a>
			{#if screen?.signup_open}
				<p>
					{screen.first_run ? at.noAccountYet : at.needAccount}
					<a class="text-link underline-offset-2 hover:text-link-hover hover:underline" href={signupHref}>
						{screen.first_run ? at.createYourAccount : at.registerNow}
					</a>
				</p>
			{/if}
		</div>
	{/if}
</AuthCard>
