/** Web only: react-native-web leaves accessibilityState out of the page, so a screen reader never hears what is selected, checked or open.
 *  scripts/babel-aria-state.js adds these to every element with an accessibilityState; aria-… written on the element itself wins. */
type State = { selected?: boolean; checked?: boolean | 'mixed'; expanded?: boolean; busy?: boolean; disabled?: boolean | null } | null | undefined;
const PICKED: Record<string, string> = { tab: 'aria-selected', option: 'aria-selected', row: 'aria-selected', gridcell: 'aria-selected', radio: 'aria-checked', checkbox: 'aria-checked', switch: 'aria-checked', menuitem: 'aria-current', link: 'aria-current' };
export function ariaState(s: State, role?: string | null): Record<string, unknown> {
  const out: Record<string, unknown> = {}; if (!s) return out;
  // A page may say "selected" only of a tab or a list item; of a button it is "pressed".
  if (s.selected != null) out[PICKED[role ?? ''] ?? 'aria-pressed'] = s.selected;
  if (s.checked != null) out[role === 'button' || !role ? 'aria-pressed' : 'aria-checked'] = s.checked;
  for (const k of ['expanded', 'busy', 'disabled'] as const) if (s[k] != null) out[`aria-${k}`] = s[k];
  return out;
}
/** The same for accessibilityValue: how far a slider or a bar is. A slider must have a number; one that only has words says them. */
export function ariaValue(v: { min?: number; max?: number; now?: number; text?: string } | null | undefined): Record<string, unknown> {
  const out: Record<string, unknown> = {}; for (const k of ['min', 'max', 'now', 'text'] as const) if (v?.[k] != null) out[`aria-value${k}`] = v[k];
  return out;
}
