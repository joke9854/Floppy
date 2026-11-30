<script lang="ts">
	import { goto } from '$app/navigation';
	import AuthCard from '#lib/auth/AuthCard.svelte';
	import { formErrors } from '#lib/auth/screen.ts';
	import { at } from '#lib/auth/strings.ts';
	import { djangoWrite } from '#lib/csrf.ts';
	import { BASE } from '#lib/paths.ts';
	import Button from '#lib/ui/Button.svelte';
	import TextField from '#lib/ui/TextField.svelte';

	let username = $state('');
	let recoveryCode = $state('');
	let authenticatorCode = $state('');
	let password1 = $state('');
	let password2 = $state('');
	let errors = $state<Record<string, string>>({});
	let busy = $state(false);
	let ready = $state(false);
	$effect(() => {
		ready = true;
	});

	/** Django's password recovery (users/password_recover.html) through POST /api/v1/auth/password/recover/. */
	async function recover(event: SubmitEvent) {
		event.preventDefault();
		errors = {};
		busy = true;
		try {
			const response = await djangoWrite('/api/v1/auth/password/recover/', 'POST', {
				username,
				recovery_code: recoveryCode,
				authenticator_code: authenticatorCode,
				new_password1: password1,
				new_password2: password2
			});
			if (response.ok) {
				await goto(`${BASE}/login?recovered=1`);
				return;
			}
			const found = response.status === 400 ? formErrors(await response.json()) : {};
			errors = Object.keys(found).length ? found : { '': response.status === 429 ? at.tooMany : at.recoverFailed };
		} catch {
			errors = { '': at.noServer };
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head>
	<title>Reset your password · Floppy</title>
</svelte:head>

<AuthCard title={at.recoverTitle} sub={at.recoverSub}>
	<form class="mt-6 flex flex-col gap-4" method="post" onsubmit={recover}>
		<TextField
			label={at.username}
			name="username"
			autocomplete="username"
			required
			error={errors.username}
			bind:value={username}
		/>
		<TextField
			label={at.recoveryCode}
			name="recovery_code"
			autocomplete="off"
			error={errors.recovery_code}
			bind:value={recoveryCode}
		/>
		<TextField
			label={at.authenticatorCode}
			name="authenticator_code"
			autocomplete="one-time-code"
			inputmode="numeric"
			error={errors.authenticator_code}
			bind:value={authenticatorCode}
		/>
		<p class="-mt-2 text-xs text-muted">{at.authenticatorHint}</p>
		<TextField
			label={at.newPassword}
			name="new_password1"
			type="password"
			autocomplete="new-password"
			required
			error={errors.new_password1}
			bind:value={password1}
		/>
		<TextField
			label={at.confirmNewPassword}
			name="new_password2"
			type="password"
			autocomplete="new-password"
			required
			error={errors.new_password2}
			bind:value={password2}
		/>
		{#if errors['']}
			<p role="alert" class="text-sm text-error">{errors['']}</p>
		{/if}
		<Button variant="primary" type="submit" disabled={busy || !ready} class="mt-2 w-full">{at.recover}</Button>
	</form>
	<p class="mt-6 text-sm">
		<a class="text-link underline-offset-2 hover:text-link-hover hover:underline" href="{BASE}/login">
			{at.backToSignIn}
		</a>
	</p>
</AuthCard>
