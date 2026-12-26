// UX 52: files made in the background (POST /admin/exports). Pure parts here; the list on screen is pages/ExportTray.tsx.
export type ExportJob = { id: string; name: string; status: 'working' | 'ready' | 'failed'; at: number; doneAt?: number; size?: number; error?: string; direct?: boolean; path: string; until: number };
export const EXPORT_EVENT = 'vl-export';
const mins = (ms: number) => Math.max(1, Math.round(ms / 60_000));
/** The line under a file's name. */
export function exportLine(j: ExportJob, now: number): string {
  if (j.status === 'working') return 'Being made. You can keep working.';
  if (j.status === 'ready') return `Ready to download${j.size ? ` · ${j.size >= 1048576 ? `${(j.size / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(j.size / 1024))} KB`}` : ''} · kept ${mins(j.until - now)} more min`;
  return j.error || 'It could not be made.';
}
export const anyWorking = (js: ExportJob[] | null | undefined): boolean => !!js?.some(j => j.status === 'working');
