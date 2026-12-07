// R132 screen 60: the server refused a post because it breaks a rule (safety_rules.py, features.safetyRules, OFF). Says which rule, which warning it is and
// how to appeal (IT Rules 2021), never how the check works. The server only answers this while that switch is ON.
import { create } from 'zustand';
import { onLeave } from './accountScope';
export type Blocked = { rule: string; warning: number; of: number; suspended: boolean };
export function readBlocked(status: number, detail: any): Blocked | null {
  if (status !== 403 || detail?.code !== 'blocked_content') return null;
  const n = (x: unknown) => (typeof x === 'number' && x > 0 ? Math.floor(x) : 0);
  return { rule: typeof detail.rule === 'string' ? detail.rule : '', warning: n(detail.warning), of: n(detail.of), suspended: detail.suspended === true };
}
export const useBlocked = create<{ b: Blocked | null }>(() => ({ b: null }));
onLeave(() => useBlocked.setState({ b: null }));   // one person's warning is never shown to the next account
export const appealWords = (b: Blocked) => `My post was blocked${b.rule ? ` (${b.rule})` : ''}. I think this is a mistake because `;
export const SUSPENDED_SIGN_IN = 'This account is suspended. To see why and to appeal, sign in with a code by SMS or email instead.';
