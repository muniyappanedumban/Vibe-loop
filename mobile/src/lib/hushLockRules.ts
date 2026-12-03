/** Lock Hush (the person's own setting): which screens ask for the phone's unlock first. Pure (test/hushLock.test.ts). */
import { CHAT_SCREENS, texts } from './vaultRules';
/** Screens that show messages, or could switch the lock off. Calls are left out: one must be answerable from the lock screen. */
const ASKS: ReadonlySet<string> = new Set([...CHAT_SCREENS, 'ChatSearch', 'Starred', 'ChatDecisions', 'HushCatchUp', 'NewChat', 'ShareToChat', 'DataUse', 'ChatSecurity',
  'HushSettings', 'HushPrivacy', 'HushChats', 'HushArchive', 'HushSecurity', 'HushStorage', 'HushVault', 'HushTab', 'HushExtras']);
const CALLS: ReadonlySet<string> = new Set(['Call', 'GroupCall', 'CallLog', 'LiveCamera']);
export const lockCovers = (screen: string, params: unknown): boolean => !CALLS.has(screen) && (ASKS.has(screen) || texts(params).some(t => /^cv_/.test(t)));
/** set: the setting as the server says it, null while it isn't loaded. saved: as this phone remembers it, undefined while that is being read, null: never known.
 *  Not known is never "off": it waits for the server, and asks if that fails. */
export function lockState(o: { set: boolean | null; saved: boolean | null | undefined; tried: boolean; unlocked: boolean }): 'open' | 'wait' | 'ask' {
  if (o.unlocked) return 'open';
  const on = o.set ?? (o.saved === undefined ? null : o.saved);
  return on === false ? 'open' : on === true ? 'ask' : o.saved === undefined || !o.tried ? 'wait' : 'ask';
}
