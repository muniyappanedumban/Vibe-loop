/** L1246 Town file library (features.townFiles, OFF): pure rules for the Hood's shared files. The server checks everything again. */
export type TownFile = { id: string; name: string; size: number; mime: string; at: number; mine: boolean; by: { name: string } | null };
const REFUSED_EXT = ['.exe', '.bat', '.cmd', '.com', '.msi', '.sh', '.js', '.jar', '.apk', '.dmg', '.html', '.htm', '.svg', '.scr', '.ps1', '.vbs'];
/** Checked before uploading, so nobody waits for a file the server will refuse. */
export function fileProblem(f: { name: string; size?: number | null }, maxMb: number): 'type' | 'size' | null {
  const n = f.name.toLowerCase();
  if (REFUSED_EXT.some(e => n.endsWith(e))) return 'type';
  if (f.size && f.size > maxMb * 1024 * 1024) return 'size';
  return null;
}
export const fileSizeLabel = (b: number) => (b >= 1024 * 1024 ? `${(b / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);
export const canRemoveFile = (f: { mine: boolean }, canRemoveAny: boolean) => f.mine || canRemoveAny;
