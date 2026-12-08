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

