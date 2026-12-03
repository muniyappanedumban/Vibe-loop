/** Under which id this installed app publishes an account's key (encryption wave; not wired yet). Until now it was platform + account: two phones of one
 *  account shared one row and replaced each other's key. Now it is random, one per account and install, made once. It is never the sign-in device id. */
export type IdStore = { get(id: string): Promise<string | null | undefined>; set(id: string, v: string): Promise<unknown>; random(n: number): Uint8Array };
export type Row = { deviceId: string; publicKey: string };
export type Server = { put(deviceId: string, publicKey: string): Promise<unknown>; rows(): Promise<Row[]>; remove(deviceId: string): Promise<unknown> };
const ID = /^ki-[0-9a-f]{32}$/; const making = new Map<string, Promise<string>>();
export class TooManyDevices extends Error { rows: Row[]; constructor(rows: Row[]) { super('Too many devices have a key for this account. Choose one to remove. Nothing was removed.'); this.rows = rows; } }
export class NotPublished extends Error { constructor() { super('This device’s key couldn’t be confirmed on the server. Nothing was removed.'); } }

export function installId(account: string, d: IdStore): Promise<string> {
  if (!account) return Promise.reject(new Error('Nobody is signed in'));
  const was = making.get(account); if (was) return was;
  const p: Promise<string> = (async () => {
    const kept = await d.get(account); if (kept !== null && kept !== undefined) { if (ID.test(kept)) return kept; throw new Error('This device’s key id can’t be read. Nothing was changed.'); }
    const b = d.random(16); if (b.length !== 16 || b.every(x => x === b[0])) throw new Error('no secure random source');
    const id = 'ki-' + [...b].map(x => x.toString(16).padStart(2, '0')).join(''); await d.set(account, id);
    if ((await d.get(account)) !== id) throw new Error('This device couldn’t keep its key id'); return id;
  })().finally(() => { if (making.get(account) === p) making.delete(account); });
  making.set(account, p); return p;
}
/** Publish, read back, and only then take the old shared row away, and only if it holds THIS device's key: another phone's key in it is left alone.
 *  `still` says whether the account is still the active one; nothing more is sent once it isn't. */
export async function publishKey(id: string, pk: string, oldId: string, s: Server, still: () => boolean): Promise<'published' | 'published, old row kept' | 'stopped'> {
  if (!still()) return 'stopped';
  try { await s.put(id, pk); }
  catch (e: any) { if (e?.status !== 409) throw e; if (!still()) return 'stopped'; throw new TooManyDevices((await s.rows()).filter(r => r.deviceId !== id)); }
  if (!still()) return 'stopped';
  const rows = await s.rows(); const mine = rows.filter(r => r.deviceId === id);
  if (mine.length !== 1 || mine[0].publicKey !== pk) throw new NotPublished();
  const old = rows.find(r => r.deviceId === oldId); if (!old || oldId === id) return 'published';
  if (old.publicKey !== pk) return 'published, old row kept';
  if (!still()) return 'stopped';
  try { await s.remove(oldId); return 'published'; } catch { return 'published, old row kept'; }
}
