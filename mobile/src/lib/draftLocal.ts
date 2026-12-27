// R187 section 17 (bg vibeloop4): the device copy of a draft, pure parts (no React Native), so they are tested on node.
export type DraftBody = Record<string, any>;
export type LocalDraft = { kind: string; body: DraftBody; media: { uri: string; kind: string; mime?: string }[]; draftId?: string; at: number };
/** One copy per ACCOUNT and kind: another account on this phone is never offered it (the editor engine's FIX). Pure. */
export const LOCAL_KEY = (kind: string, account: string | null | undefined) => `vl.draft.local.${String(account ?? 'anon').replace(/[^\w.-]/g, '_')}.${kind}`;
export const RECOVER_FOR_MS = 7 * 24 * 3600_000;      // a week: older copies are dropped, not offered

/** Whether a saved copy is worth offering: recent, and it has words or media. Pure. */
export function worthOffering(d: LocalDraft | null | undefined, now: number): d is LocalDraft {
  if (!d || typeof d.at !== 'number' || now - d.at > RECOVER_FOR_MS) return false;
  const b = d.body ?? {};
  return !!(String(b.text ?? '').trim() || String(b.pollQ ?? '').trim() || (d.media ?? []).length);
}

/** "Continue" goes on with the same saved draft, not a second copy of it. Only when that draft wasn't changed anywhere else after this copy was
 *  written (a minute for clocks that differ and for our own last save); otherwise a new draft, so neither is lost. Pure. */
export const sameDraft = <D extends { id: string; device: string; updatedAt: number }>(d: LocalDraft, saved: D[], device: string): D | null =>
  saved.find(x => x.id === d.draftId && x.device === device && x.updatedAt <= d.at + 60_000) ?? null;


// ---- UX gap 16 (features.formResume, OFF): long set-up forms (store, business) keep what was typed on this phone ----
/** One copy per ACCOUNT and form, like the composer's. Pure. */
export const FORM_KEY = (form: string, account: string | null | undefined) => `vl.form.${String(account ?? 'anon').replace(/[^\w.-]/g, '_')}.${form}`;
export const FORM_KEEP_MS = 30 * 24 * 3600_000;      // a month: older copies are dropped, not offered
export const FORMS = ['storeOpen', 'businessSetup'] as const;      // every form that keeps a copy (an account leaving the phone takes them all)
export type FormCopy<T> = { value: T; at: number };
/** Whether a kept form is worth putting back: it parses, has a value, and is recent. Pure. */
export function formWorth<T>(d: FormCopy<T> | null | undefined, now: number): d is FormCopy<T> {
  return !!d && typeof d.at === 'number' && now - d.at <= FORM_KEEP_MS && d.value != null && typeof d.value === 'object';
}
