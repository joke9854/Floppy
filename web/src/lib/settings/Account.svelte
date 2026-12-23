<script lang="ts">
	import UserIcon from '@lucide/svelte/icons/user';
	import Lock from '@lucide/svelte/icons/lock';
	import Shield from '@lucide/svelte/icons/shield';
	import Save from '@lucide/svelte/icons/save';
	import Eye from '@lucide/svelte/icons/eye';
	import EyeOff from '@lucide/svelte/icons/eye-off';
	import { invalidate } from '$app/navigation';
	import { djangoForm } from '#lib/csrf.ts';
	import { st } from './strings.ts';
	import { readAnswer, type SettingsScreen } from './types.ts';
	import StatusText from './StatusText.svelte';
	import { trackUnsaved } from './unsaved.svelte.ts';

	/**
	 * Account (account.html): the username and password forms, and the
	 * authenticator: its setup (QR and secret), replacing or deactivating it,
	 * and new recovery codes, which show once.
	 */
	let { screen }: { screen: SettingsScreen } = $props();
	const account = $derived(screen.account!);

	// svelte-ignore state_referenced_locally
	let username = $state(screen.account!.username);
	let usernameErrors = $state<string[]>([]);
	let usernameStatus = $state('');
	let passwords = $state({ old_password: '', new_password1: '', new_password2: '' });
	let passwordErrors = $state<Record<string, string[]>>({});
	let passwordStatus = $state('');
	let busy = $state<'' | 'username' | 'password'>('');

	async function saveUsername(event: SubmitEvent) {
		event.preventDefault();
		busy = 'username';
		usernameStatus = '';
		try {
			const answer = await readAnswer(await djangoForm(account.save_url, { username }, { json: true }));
			usernameErrors = answer.errors?.username ?? answer.errors?.__all__ ?? [];
			if (answer.saved) {
				usernameStatus = st.usernameSaved;
				await invalidate('floppy:settings');
			} else if (!usernameErrors.length) usernameStatus = st.failed;
		} catch {
			usernameStatus = st.failed;
		} finally {
			busy = '';
		}
	}

	async function savePassword(event: SubmitEvent) {
		event.preventDefault();
		busy = 'password';
		passwordStatus = '';
		try {
			const answer = await readAnswer(await djangoForm(account.save_url, { ...passwords }, { json: true }));
			passwordErrors = answer.errors ?? {};
			if (answer.saved) {
				passwords = { old_password: '', new_password1: '', new_password2: '' };
				passwordStatus = st.passwordSaved;
			} else if (!Object.keys(passwordErrors).length) passwordStatus = st.failed;
		} catch {
			passwordStatus = st.failed;
		} finally {
			busy = '';
		}
	}

	trackUnsaved(() => username !== account.username || Object.values(passwords).some(Boolean));

	let shown = $state<Record<string, boolean>>({});

	// The authenticator (account.html's four actions, answered as JSON).
	let setup = $state<{ secret: string; qr: string } | null>(null);
	let code = $state('');
	let codeErrors = $state<string[]>([]);
	let freshCodes = $state<string[]>([]);
	let regenPassword = $state('');
	let regenErrors = $state<string[]>([]);
	let recoveryStatus = $state('');
	let recoveryBusy = $state(false);

	type AuthenticatorAnswer = {
		saved?: boolean;
		errors?: Record<string, string[]>;
		authenticator_secret?: string;
		authenticator_qr?: string;
		recovery_codes?: string[];
	};

	async function authenticator(fields: Record<string, string>): Promise<AuthenticatorAnswer | null> {
		recoveryBusy = true;
		recoveryStatus = '';
		try {
			const response = await djangoForm(account.save_url, fields, { json: true });
			const body = (await response.json().catch(() => ({}))) as AuthenticatorAnswer;
			if (!response.ok && !body.errors) recoveryStatus = st.failed;
			if (body.authenticator_secret) setup = { secret: body.authenticator_secret, qr: body.authenticator_qr ?? '' };
			return body;
		} catch {
			recoveryStatus = st.failed;
			return null;
		} finally {
			recoveryBusy = false;
		}
	}

	// A pending setup's secret, made once and kept until it is verified.
	$effect(() => {
		if (!account.authenticator_enabled && !setup) void authenticator({ action: 'authenticator_secret' });
	});

	async function verify(event: SubmitEvent) {
		event.preventDefault();
		const answer = await authenticator({ action: 'enable_authenticator', code });
		codeErrors = answer?.errors?.code ?? answer?.errors?.__all__ ?? [];
		if (answer?.saved && answer.recovery_codes) {
			freshCodes = answer.recovery_codes;
			setup = null;
			code = '';
			recoveryStatus = st.authenticatorEnabled;
			await invalidate('floppy:settings');
		}
	}

	async function replace(action: 'start_authenticator_setup' | 'disable_authenticator') {
		const answer = await authenticator({ action });
		if (answer?.saved) {
			freshCodes = [];
			if (action === 'disable_authenticator') recoveryStatus = st.authenticatorDeactivated;
			await invalidate('floppy:settings');
		}
	}

	async function regenerate(event: SubmitEvent) {
		event.preventDefault();
		const answer = await authenticator({ action: 'regenerate_recovery_codes', current_password: regenPassword });
		regenErrors = answer?.errors?.current_password ?? answer?.errors?.__all__ ?? [];
		if (answer?.saved && answer.recovery_codes) {
			freshCodes = answer.recovery_codes;
			regenPassword = '';
			recoveryStatus = st.codesRegenerated;
			await invalidate('floppy:settings');
		}
	}

	const fields = [
		{ name: 'old_password', label: st.currentPassword, autocomplete: 'current-password' },
		{ name: 'new_password1', label: st.newPassword, autocomplete: 'new-password' },
		{ name: 'new_password2', label: st.confirmPassword, autocomplete: 'new-password' }
	] as const;
</script>

<section class="ct-settings-section">
	<h2><UserIcon class="ct-settings-icon" aria-hidden="true" />{st.profile}</h2>
	<form class="ct-settings-form" onsubmit={saveUsername}>
		<label class="ct-settings-field">
			{st.username}
			<input
				name="username"
				autocomplete="username"
				required
				aria-invalid={usernameErrors.length ? 'true' : undefined}
				bind:value={username}
				disabled={account.is_demo}
			/>
			{#each usernameErrors as message (message)}<small class="ct-settings-error">{message}</small>{/each}
		</label>
		<div class="ct-settings-actions">
			<StatusText text={usernameStatus} />
			<button type="submit" class="ct-settings-button is-primary" disabled={busy !== '' || account.is_demo}>
				<Save class="size-4" aria-hidden="true" />{st.saveChanges}
			</button>
		</div>
	</form>
</section>

<section class="ct-settings-section">
	<h2><Lock class="ct-settings-icon" aria-hidden="true" />{st.changePassword}</h2>
	<form class="ct-settings-form is-password" onsubmit={savePassword}>
		{#each fields as field (field.name)}
			<label class="ct-settings-field">
				{field.label}
				<span class="ct-settings-secret">
					<input
						type={shown[field.name] ? 'text' : 'password'}
						name={field.name}
						autocomplete={field.autocomplete}
						required
						aria-invalid={passwordErrors[field.name]?.length ? 'true' : undefined}
						bind:value={passwords[field.name]}
					/>
					<button
						type="button"
						aria-label={shown[field.name] ? st.hidePassword : st.showPassword}
						aria-pressed={shown[field.name] ?? false}
						onclick={() => (shown[field.name] = !shown[field.name])}
					>
						{#if shown[field.name]}<EyeOff class="size-4" aria-hidden="true" />{:else}<Eye
								class="size-4"
								aria-hidden="true"
							/>{/if}
					</button>
				</span>
				{#each passwordErrors[field.name] ?? [] as message (message)}<small class="ct-settings-error">
						{message}
					</small>{/each}
			</label>
		{/each}
		{#each passwordErrors.__all__ ?? [] as message (message)}<small class="ct-settings-error">{message}</small>{/each}
		<div class="ct-settings-actions">
			<StatusText text={passwordStatus} />
			<button type="submit" class="ct-settings-button is-primary" disabled={busy !== ''}>
				<Save class="size-4" aria-hidden="true" />{st.updatePassword}
			</button>
		</div>
	</form>
</section>

<!-- Sign-up's "set up authenticator" button lands here. This page's code loads
     after the navigation, too late for the router's own scroll to the hash. -->
<section
	class="ct-settings-section scroll-mt-4"
	id="authenticator"
	{@attach (node) => {
		if (location.hash === '#authenticator') node.scrollIntoView();
	}}
>
	<h2><Shield class="ct-settings-icon" aria-hidden="true" />{st.recovery}</h2>
	<p class="ct-settings-note">{st.recoveryNote}</p>
	{#if account.authenticator_enabled}
		<p class="ct-settings-status is-on">{st.authenticatorOn}</p>
		<p class="ct-settings-note">{st.authenticatorManage}</p>
		<div class="ct-settings-actions is-start">
			<button
				type="button"
				class="ct-settings-button is-primary"
				disabled={recoveryBusy}
				onclick={() => replace('start_authenticator_setup')}
			>
				{st.addAuthenticator}
			</button>
			<button
				type="button"
				class="ct-settings-button is-danger"
				disabled={recoveryBusy}
				onclick={() => replace('disable_authenticator')}
			>
				{st.deactivateAuthenticator}
			</button>
		</div>
	{/if}
	{#if setup}
		<div class="ct-settings-totp">
			<div class="ct-settings-rows">
				<p>{st.scanStep}</p>
				<small class="ct-settings-note">{st.manualSecret}</small>
				<code class="ct-settings-code">{setup.secret}</code>
				<p>{st.verifyStep}</p>
			</div>
			{#if setup.qr}<img src={setup.qr} alt={st.qrAlt} width="168" height="168" />{/if}
		</div>
		<form class="ct-settings-form" onsubmit={verify}>
			<label class="ct-settings-field">
				{st.authenticatorCode}
				<input
					name="code"
					inputmode="numeric"
					autocomplete="one-time-code"
					maxlength="6"
					placeholder="123456"
					required
					bind:value={code}
				/>
				{#each codeErrors as message (message)}<small class="ct-settings-error">{message}</small>{/each}
			</label>
			<div class="ct-settings-actions">
				<button type="submit" class="ct-settings-button is-primary" disabled={recoveryBusy}>
					{st.verifyAuthenticator}
				</button>
			</div>
		</form>
	{/if}
	<div class="ct-settings-rows ct-settings-divided">
		<p class="ct-settings-note">{st.unusedCodes} <b>{account.unused_recovery_codes}</b></p>
		{#if freshCodes.length}
			<p class="ct-settings-warning">{st.saveCodes}</p>
			<ul class="ct-settings-codes">
				{#each freshCodes as value (value)}<li>{value}</li>{/each}
			</ul>
		{/if}
		<form class="ct-settings-form" onsubmit={regenerate}>
			<label class="ct-settings-field">
				{st.currentPassword}
				<input type="password" autocomplete="current-password" required bind:value={regenPassword} />
				{#each regenErrors as message (message)}<small class="ct-settings-error">{message}</small>{/each}
			</label>
			<div class="ct-settings-actions">
				<StatusText text={recoveryStatus} />
				<button type="submit" class="ct-settings-button is-primary" disabled={recoveryBusy}>
					{st.regenerateCodes}
				</button>
			</div>
		</form>
	</div>
</section>

{#if account.social_connections_url}
	<section class="ct-settings-section">
		<h2>{st.thirdParty}</h2>
		<p class="ct-settings-note">{st.thirdPartyNote}</p>
		<div>
			<a class="ct-settings-button" href={account.social_connections_url} data-sveltekit-reload>
				{st.manageConnections}
			</a>
		</div>
	</section>
{/if}
