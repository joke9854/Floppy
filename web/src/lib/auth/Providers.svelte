<script lang="ts">
	import { csrfToken } from '#lib/csrf.ts';
	import { providerAction, type SignInProvider } from './screen.ts';
	import { at } from './strings.ts';

	/**
	 * Single sign-on buttons (socialaccount/snippets/provider_list.html). Each
	 * posts to Django's provider sign-in, whose callback comes back to `next`.
	 */
	let {
		providers,
		next,
		divider = false,
		redirect = false
	}: {
		providers: SignInProvider[];
		next: string;
		/** "Or continue with", under a password form. */
		divider?: boolean;
		/** REDIRECT_LOGIN_TO_SSO: with one provider, straight to it. */
		redirect?: boolean;
	} = $props();

	let csrf = $state('');
	let list = $state<HTMLElement>();

	$effect(() => {
		if (!providers.length) return;
		csrfToken()
			.then((token) => {
				csrf = token;
			})
			.catch(() => {});
	});

	$effect(() => {
		if (csrf && redirect && providers.length === 1) list?.querySelector('form')?.submit();
	});
</script>

{#if providers.length}
	<div class="ct-entrance-providers" bind:this={list}>
		{#if divider}<p>{at.orContinueWith}</p>{/if}
		{#each providers as provider (provider.id)}
			<form method="post" action={providerAction(provider, next)} data-sso>
				<input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
				<button type="submit" class="ct-entrance-submit is-quiet ct-focus" disabled={!csrf}>
					{at.continueWith(provider.name)}
				</button>
			</form>
		{/each}
	</div>
{/if}
