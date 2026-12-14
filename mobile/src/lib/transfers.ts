// File transfers (register row N12): the pure part of the Hush screen. No storage and no network here, so it runs in the node tests.
export type TransferRow = { id: string; at?: number; name: string; cancelled: boolean; doneFiles: number; totalFiles: number; receivedBytes: number; totalBytes: number; complete: boolean };
export type Picked = { uri: string; name: string; size: number; mime: string };

export function sizeText(bytes: number): string {
  if (!(bytes > 0)) return '0 KB';
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(bytes < 10 * 1024 * 1024 ? 1 : 0)} MB`;
  return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`;
}
export const percent = (received: number, total: number) => (total > 0 ? Math.max(0, Math.min(100, Math.floor((received / total) * 100))) : 0);
export const stateOf = (r: TransferRow): 'stopped' | 'done' | 'sending' => (r.cancelled && !r.complete ? 'stopped' : r.complete ? 'done' : 'sending');
/** "5 minutes", "45 seconds": how long a link opens, from the server's number. */
export const viewText = (sec: number) => (sec >= 120 ? `${Math.round(sec / 60)} minutes` : sec >= 60 ? '1 minute' : `${Math.max(1, Math.round(sec))} seconds`);
/** The transfer's name: the one file's own name, or how many files. */
export const nameFor = (files: Picked[]) => (files.length === 1 ? files[0].name : `${files.length} files`).slice(0, 120);
/** Why these files cannot be sent, in one sentence, or null. Two files with one name would be one path on the server. */
export function problem(files: Picked[], fileCap: number, available: number): string | null {
  if (!files.length) return 'Choose at least one file';
  const seen = new Set<string>();
  for (const f of files) { const k = f.name.toLowerCase(); if (seen.has(k)) return `Two files are named ${f.name}. Rename one first.`; seen.add(k); }
  const empty = files.find(f => !(f.size > 0)); if (empty) return `${empty.name} is empty`;
  const big = files.find(f => f.size > fileCap); if (big) return `${big.name} is larger than your ${sizeText(fileCap)} limit for one file`;
  if (files.reduce((n, f) => n + f.size, 0) > available) return `These files need more than the ${sizeText(available)} you have left`;
  return null;
}
