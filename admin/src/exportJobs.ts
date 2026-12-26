// UX 52: files made in the background (POST /admin/exports). Pure parts here; the list on screen is pages/ExportTray.tsx.
export type ExportJob = { id: string; name: string; status: 'working' | 'ready' | 'failed'; at: number; doneAt?: number; size?: number; error?: string; direct?: boolean; path: string; until: number };
export const EXPORT_EVENT = 'vl-export';
/** A file that is ready within this time is saved at once; after it the page goes on and the file waits in the list. */
export const QUICK_MS = 12_000;
const mins = (ms: number) => Math.max(1, Math.round(ms / 60_000));
/** The line under a file's name. */
export function exportLine(j: ExportJob, now: number): string {
  if (j.status === 'working') return 'Being made. You can keep working.';
  if (j.status === 'ready') return `Ready to download${j.size ? ` · ${j.size >= 1048576 ? `${(j.size / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(j.size / 1024))} KB`}` : ''} · kept ${mins(j.until - now)} more min`;
  return j.error || 'It could not be made.';
}
export const anyWorking = (js: ExportJob[] | null | undefined): boolean => !!js?.some(j => j.status === 'working');

/** What a page does for a file: every admin file goes this way (api.ts downloadCsv). */
export type Steps = { start: () => Promise<string>; look: (id: string) => Promise<ExportJob | undefined>; save: (id: string) => Promise<void>; gone: (id: string) => Promise<unknown>; straight: () => Promise<void>; show: () => void; wait: (ms: number) => Promise<void>; now: () => number };
/** Ready within QUICK_MS: saved at once and taken off the list. Slower: 'later', it waits in the list. Failed: the reason, and Try again stays in the list. */
export async function inBackground(s: Steps): Promise<'saved' | 'later'> {
  const id = await s.start(), began = s.now(); let told = false;
  for (let wait = 300; s.now() - began < QUICK_MS; wait = Math.min(1500, wait * 1.5)) {
    await s.wait(wait);
    const j = await s.look(id);
    if (!j) return 'later';      // taken off the list by the person meanwhile
    if (j.status === 'ready') { await s.save(id); await s.gone(id); if (told) s.show(); return 'saved'; }
    if (j.status === 'failed' && j.direct) { await s.gone(id); await s.straight(); return 'saved'; }      // it asks to confirm it's you, or is too big to keep
    if (j.status === 'failed') { s.show(); throw new Error(`${j.error || 'The file could not be made.'} Try again under Files at the bottom.`); }
    if (!told && s.now() - began > 1500) { told = true; s.show(); }
  }
  if (!told) s.show();
  return 'later';
}
