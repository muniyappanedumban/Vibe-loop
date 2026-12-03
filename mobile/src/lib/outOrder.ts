import type { OutItem } from './outbox';
// Words of one chat leave the outbox in the order they were written. Files take long, so words don't wait for them; a message that failed, was paused or has to wait long for its next try holds nobody up.
const LONG_MS = 30_000;
type I = Pick<OutItem, 'id' | 'account' | 'kind' | 'path' | 'file' | 'status' | 'at' | 'body' | 'nextAt'>;
const open = (i: I) => i.kind === 'msg' && !i.file && (i.status === 'queued' || i.status === 'sending') && (i.nextAt ?? 0) - Date.now() < LONG_MS;
export const textsWaiting = <T extends I>(items: T[], account: string | null | undefined, path: string): T[] => items.filter(i => open(i) && i.account === account && i.path === path);
export const waitsForEarlier = (it: I, items: I[]): boolean => { if (it.kind !== 'msg' || it.file) return false; const q = textsWaiting(items, it.account, it.path); return q.length > 0 && q[0].id !== it.id && q.some(i => i.id === it.id); };
