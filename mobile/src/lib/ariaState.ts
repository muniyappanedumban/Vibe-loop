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
