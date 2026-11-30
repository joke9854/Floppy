<script lang="ts">
	import { goto } from '$app/navigation';
	import AuthCard from '#lib/auth/AuthCard.svelte';
	import { headlessErrors } from '#lib/auth/screen.ts';
	import { at } from '#lib/auth/strings.ts';
	import { djangoWrite } from '#lib/csrf.ts';
	import { BASE } from '#lib/paths.ts';
	import Button from '#lib/ui/Button.svelte';
	import TextField from '#lib/ui/TextField.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	let username = $state('');
	let password = $state('');
	let password2 = $state('');
	let errors = $state<Record<string, string>>({});
	let busy = $state(false);
	let ready = $state(false);
	let closed = $state(false);
	$effect(() => {
		ready = true;
	});

	// Sign-up is closed unless REGISTRATION or the first account (the adapter); unknown: try.
	const open = $derived(!closed && data.screen?.signup_open !== false && !data.screen?.social_only);

	/** allauth headless sign-up (Django's CustomSignupForm rules); the new account is signed in. */
	async function signUp(event: SubmitEvent) {
		event.preventDefault();
		errors = {};
		if (password !== password2) {
			errors = { password2: at.passwordsDiffer };
			return;
		}
		busy = true;
		try {
			const response = await djangoWrite('/_allauth/browser/v1/auth/signup', 'POST', { username, password });
			if (response.ok) {
				// A new account starts in guided setup, as Django's sign-up does (P4-P6).
				await goto(`${BASE}/setup`, { invalidateAll: true });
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
			busy = false;
		}
	}
</script>

<svelte:head>
	<title>Create your account · Floppy</title>
</svelte:head>

<AuthCard title={at.signUpTitle} sub={open ? at.signUpSub : ''}>
	{#if open}
		<form class="mt-6 flex flex-col gap-4" method="post" onsubmit={signUp}>
			<TextField
				label={at.username}
				name="username"
				autocomplete="username"
				required
				error={errors.username}
				bind:value={username}
			/>
			<TextField
				label={at.password}
				name="password"
				type="password"
				autocomplete="new-password"
				required
				error={errors.password}
				bind:value={password}
			/>
			<TextField
				label={at.confirmPassword}
				name="password2"
				type="password"
				autocomplete="new-password"
				required
				error={errors.password2}
				bind:value={password2}
			/>
			{#if errors['']}
				<p role="alert" class="text-sm text-error">{errors['']}</p>
			{/if}
			<Button variant="primary" type="submit" disabled={busy || !ready} class="mt-2 w-full">{at.signUp}</Button>
		</form>
	{:else}
		<p role="alert" class="mt-6 text-sm text-muted">{at.signUpClosed}</p>
	{/if}
	<p class="mt-6 text-sm text-muted">
		{at.haveAccount}
		<a
			class="text-link underline-offset-2 hover:text-link-hover hover:underline"
			href="{BASE}/login?next={encodeURIComponent(data.next)}"
		>
			{at.signInTitle}
		</a>
	</p>
</AuthCard>
