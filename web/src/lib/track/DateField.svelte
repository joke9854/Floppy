<script lang="ts">
	import CalendarClock from '@lucide/svelte/icons/calendar-clock';
	import X from '@lucide/svelte/icons/x';
	import { DropdownMenu } from 'bits-ui';
	import { t } from '#lib/strings.ts';
	import { tt } from './strings.ts';

	export type DateAction = 'start-now' | 'just-finished' | 'release-date' | 'now' | 'copy' | 'clear';

	/**
	 * A play date (the Django dialog's date_time_picker.html): one control,
	 * as the page's, with the native date and time input, None (x) and a menu
	 * of the quick actions (Start Now, Just Finished, Release Date, Now, Copy
	 * from the other date; not in Episode Plays: no copyLabel). The value is
	 * the page's;
	 * a stored fraction of a second stays in it until the user edits the date.
	 */
	let {
		id,
		label,
		value,
		trackTime,
		releaseLabel,
		copyLabel,
		oninput,
		onaction
	}: {
		id: string;
		label: string;
		value: string;
		trackTime: boolean;
		releaseLabel: string;
		copyLabel: string;
		oninput: (value: string) => void;
		onaction: (action: DateAction) => void;
	} = $props();

	// The native input shows seconds at most; the posted value keeps the rest.
	const shown = $derived(trackTime ? value.replace(/\.\d+$/, '') : value.slice(0, 10));
	const item =
		'flex h-10 cursor-pointer items-center rounded-ct-xs px-3 text-[14px] font-semibold text-text-secondary outline-none data-highlighted:bg-white/8 data-highlighted:text-text data-disabled:cursor-default data-disabled:opacity-40';
</script>

<div class="ct-track-date">
	<label class="ct-track-label" for={id}>{label}</label>
	<div class="ct-track-date__control">
		<input
			{id}
			class="ct-track-date__input"
			type={trackTime ? 'datetime-local' : 'date'}
			step={trackTime ? 1 : undefined}
			value={shown}
			onchange={(event) => oninput(event.currentTarget.value)}
		/>
		{#if value}
			<button
				type="button"
				class="ct-track-icon"
				aria-label={tt.clearDate}
				title={tt.clearDate}
				onclick={() => onaction('clear')}
			>
				<X class="size-4" aria-hidden="true" />
			</button>
		{/if}
		<DropdownMenu.Root>
			<DropdownMenu.Trigger class="ct-track-date__menu" aria-label={tt.dateQuickActions(label)}>
				<CalendarClock class="size-4" aria-hidden="true" />
				<span>{tt.dateShortcuts}</span>
			</DropdownMenu.Trigger>
			<DropdownMenu.Portal>
				<DropdownMenu.Content
					side="bottom"
					align="end"
					sideOffset={6}
					class="ct-menu z-[60] min-w-[200px] p-1.5 outline-none"
				>
					<DropdownMenu.Item class={item} onSelect={() => onaction('start-now')}>{tt.startNow}</DropdownMenu.Item>
					<DropdownMenu.Item class={item} onSelect={() => onaction('just-finished')}>
						{tt.justFinished}
					</DropdownMenu.Item>
					<DropdownMenu.Item class={item} disabled={!releaseLabel} onSelect={() => onaction('release-date')}>
						{t.releaseDate}
					</DropdownMenu.Item>
					<DropdownMenu.Item class={item} onSelect={() => onaction('now')}>{tt.now}</DropdownMenu.Item>
					{#if copyLabel}
						<DropdownMenu.Item class={item} onSelect={() => onaction('copy')}>
							{tt.copyFrom(copyLabel)}
						</DropdownMenu.Item>
					{/if}
				</DropdownMenu.Content>
			</DropdownMenu.Portal>
		</DropdownMenu.Root>
	</div>
</div>
