// The list of this phone's keys ("<account id>.<secret>"): one an account, the newest ten. Pure, tested.
export const MAX_KEYS = 10;      // the server reads ten
const id = (k: string) => k.slice(0, k.indexOf('.'));
const ok = (k: unknown): k is string => typeof k === 'string' && k.indexOf('.') > 0 && k.length <= 120;
export function readKeys(v: string | null | undefined): string[] {
  try { const l = JSON.parse(v || '[]'); return Array.isArray(l) ? l.filter(ok).slice(-MAX_KEYS) : []; } catch { return []; }
}
export const keepKey = (l: string[], k: string): string[] => (ok(k) ? [...l.filter(x => id(x) !== id(k)), k].slice(-MAX_KEYS) : l);
export const dropKey = (l: string[], account: string): string[] => l.filter(k => id(k) !== account);
export const keyOf = (l: string[], account: string): string | undefined => l.find(k => id(k) === account);
