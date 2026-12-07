// Campaign drafts kept on this device (owner's advertising spec, audit D/C4). features['adworks.autosave'], OFF. Pure: the storage is passed in.
export const DRAFT_PREFIX = 'adworks.draft.', DRAFT_DAYS = 7;
export const autosaveOn = (f: Record<string, unknown> | null | undefined) => f?.['adworks.autosave'] === true;
type Store = Pick<Storage, 'getItem' | 'setItem' | 'removeItem' | 'key' | 'length'>;
type Saved = { at: number; base: string; d: Record<string, unknown> };
export const draftKey = (advertiser: string, campaign?: string) => `${DRAFT_PREFIX}${advertiser}.${campaign ?? 'new'}`;

/** `base` is the form as it opened: an edit is only offered again if the campaign is still the same. */
export function keepDraft(s: Store, key: string, base: string, d: object, now: number): void {
  try { if (JSON.stringify(d) === base) s.removeItem(key); else s.setItem(key, JSON.stringify({ at: now, base, d })); } catch { /* storage full or blocked: nothing is kept */ }
}
/** The unfinished draft, or null. Only fields the form has today, of the same kind, come back; everything else keeps the form's own value. */
export function findDraft<T extends object>(s: Store, key: string, fresh: T, now: number, editing: boolean): { at: number; d: T } | null {
  try {
    const x = JSON.parse(s.getItem(key) ?? 'null') as Saved | null;
    if (!x || typeof x.at !== 'number' || !x.d || typeof x.d !== 'object') return null;
    if (now - x.at > DRAFT_DAYS * 864e5 || (editing && x.base !== JSON.stringify(fresh))) { s.removeItem(key); return null; }
    const kind = (v: unknown) => (Array.isArray(v) ? 'array' : v === null ? 'null' : typeof v);
    const d = Object.fromEntries(Object.entries(fresh).map(([k, v]) => [k, k in x.d && kind(x.d[k]) === kind(v) ? x.d[k] : v])) as T;
    return { at: x.at, d };
  } catch { return null; }
}
export function dropDrafts(s: Store): void {
  try { for (const k of Array.from({ length: s.length }, (_, i) => s.key(i))) if (k?.startsWith(DRAFT_PREFIX)) s.removeItem(k); } catch { /* blocked */ }
}
