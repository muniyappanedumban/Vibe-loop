/** An account's own key pair on this device: read, or made ONCE (F8 wave; not wired yet).
 *  Two first calls at once each made a pair; the kept, the published and the used one could differ. One promise per account, removed by its own
 *  finish; a new pair is used only after it was read back from the store. An unreadable or damaged record is an error, never a reason to make a new key. */
export type Pair = { pk: string; sk: string };
export type KeyStore = { get(id: string): Promise<string | null | undefined>; set(id: string, v: string): Promise<unknown>; make(): Pair };
const going = new Map<string, Promise<Pair>>();

export function readPair(raw: string): Pair {
  let j: any; try { j = JSON.parse(raw); } catch { j = null; }
  if (!j || typeof j.pk !== 'string' || typeof j.sk !== 'string' || j.pk.length !== 44 || j.sk.length !== 44) throw new Error('This device’s encryption key can’t be read. Nothing was changed.');
  return { pk: j.pk, sk: j.sk };
}
export function keyPairOf(id: string, d: KeyStore): Promise<Pair> {
  if (!id) return Promise.reject(new Error('Nobody is signed in'));
  const was = going.get(id); if (was) return was;
  const p: Promise<Pair> = (async () => {
    const raw = await d.get(id); if (raw !== null && raw !== undefined) return readPair(raw);
    const made = d.make(); await d.set(id, JSON.stringify(made));
    const back = await d.get(id); if (back === null || back === undefined) throw new Error('This device couldn’t keep its encryption key');
    const kept = readPair(back);
    if (kept.pk !== made.pk || kept.sk !== made.sk) throw new Error('This device couldn’t keep its encryption key');
    return kept;
  })().finally(() => { if (going.get(id) === p) going.delete(id); });
  going.set(id, p); return p;
}
