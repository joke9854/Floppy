<script lang="ts">
	import { tick } from 'svelte';
	import { goto } from '$app/navigation';
	import Entrance from '#lib/auth/Entrance.svelte';
	import Field from '#lib/auth/Field.svelte';
	import Notice from '#lib/auth/Notice.svelte';
	import { formErrors } from '#lib/auth/screen.ts';
	import { at } from '#lib/auth/strings.ts';
	import Submit from '#lib/auth/Submit.svelte';
	import { djangoWrite } from '#lib/csrf.ts';
	import { BASE } from '#lib/paths.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	let username = $state('');
	// One code at a time, the authenticator's first (users/password_recover.html).
	let withRecoveryCode = $state(false);
	let code = $state('');
	let password1 = $state('');
	let password2 = $state('');
	let errors = $state<Record<string, string>>({});
	let busy = $state(false);
	let ready = $state(false);
	let form = $state<HTMLFormElement>();
	$effect(() => {
		ready = true;
	});

	async function switchCode() {
		withRecoveryCode = !withRecoveryCode;
		code = '';
		errors = {};
		await tick();
		form?.querySelector<HTMLInputElement>('input[name$="_code"]')?.focus();
	}

	/** Django's password recovery (users/password_recover.html) through POST /api/v1/auth/password/recover/. */
	async function recover(event: SubmitEvent) {
		event.preventDefault();
		if (busy) return;
		errors = {};
		// Checked here too: a try against the server counts towards its limit.
		if (password1 !== password2) {
			errors = { new_password2: at.passwordsDiffer };
			return;
		}
		busy = true;
		try {
			const response = await djangoWrite('/api/v1/auth/password/recover/', 'POST', {
				username,
				recovery_code: withRecoveryCode ? code : '',
				authenticator_code: withRecoveryCode ? '' : code,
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

<Entrance title={at.recoverTitle} sub={at.recoverSub} posters={data.screen?.posters}>
	{#if errors['']}
		<Notice tone="error">{errors['']}</Notice>
	{/if}
	<form method="post" onsubmit={recover} bind:this={form}>
		<div class="ct-entrance-fields">
			<Field
				label={at.username}
				placeholder={at.usernameHint}
				name="username"
				autocomplete="username"
				required
				error={errors.username}
				bind:value={username}
			/>
			{#if withRecoveryCode}
				<Field
					label={at.recoveryCode}
					placeholder={at.recoveryCodeHint}
					name="recovery_code"
					autocomplete="off"
					required
					error={errors.recovery_code}
					bind:value={code}
				/>
			{:else}
				<Field
					label={at.authenticatorCode}
					placeholder={at.authenticatorCodeHint}
					name="authenticator_code"
					autocomplete="one-time-code"
					inputmode="numeric"
					maxlength={6}
					required
					error={errors.authenticator_code}
					bind:value={code}
				/>
			{/if}
			<Field
				label={at.newPassword}
				placeholder={at.newPasswordHint}
				name="new_password1"
				type="password"
				autocomplete="new-password"
				required
				error={errors.new_password1}
				bind:value={password1}
			/>
			<Field
				label={at.confirmNewPassword}
				placeholder={at.confirmPasswordHint}
				name="new_password2"
				type="password"
				autocomplete="new-password"
				required
				error={errors.new_password2}
				bind:value={password2}
			/>
		</div>
		{#if withRecoveryCode}
			<Notice tone="info">{at.noCodeAtAll}</Notice>
		{/if}
		<Submit label={at.recover} busyLabel={at.recovering} {busy} disabled={busy || !ready} />
	</form>
	<div class="ct-entrance-links">
		<p>
			{withRecoveryCode ? at.haveAuthenticatorCode : at.noAuthenticatorCode}
			<button type="button" class="ct-focus" onclick={switchCode}>
				{withRecoveryCode ? at.useAuthenticatorCode : at.useRecoveryCode}
			</button>
		</p>
		<p><a class="ct-focus" href="{BASE}/login">{at.backToSignIn}</a></p>
	</div>
</Entrance>
