// Parts of a call (backend/app/call_parts.py): the admin's switch for this person, and their own choice in Hush settings. On only when both say so.
import { feature, useFeature } from './config';
import { useHushPrefs } from '../chat/hushPrefs';
export const CALL_PARTS = ['callRinging', 'callQuickReply', 'callWaiting', 'callMini', 'callAddPeople', 'callNoAnswer'] as const;
export type CallPart = typeof CALL_PARTS[number];
export const wants = (own: Partial<Record<CallPart, boolean>> | undefined, k: CallPart) => own?.[k] !== false;
export const partOn = (k: CallPart) => feature(k) && wants(useHushPrefs.getState().prefs.callParts, k);
export const usePart = (k: CallPart) => { const on = useFeature(k), mine = useHushPrefs(s => wants(s.prefs.callParts, k)); return on && mine; };
/** Calls live above the pages (CallHost) when one of these is on: only then can a call be made small or a second one be answered. */
export const hosted = () => partOn('callMini') || partOn('callWaiting');
