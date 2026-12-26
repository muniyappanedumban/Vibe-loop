// How outside services are doing (OutsideHealth card on All Keys): pure words; test/outsideHealth.test.ts. Server: integration_health.py.
export type Service = { name: string; configured: boolean; counted: boolean; keyAgeDays: number | null; rotateDue: boolean; lastOk: number | null; lastFail: number | null; failsInRow: number; alert: boolean; okToday: number; badToday: number; hooks: boolean; lastHook: number | null; hooks24h: number };
export type Health = { settings: { rotateDays: number; alertAfter: number }; retry: { tries: number; fails: number; restSec: number }; limits: Record<string, [number, number]>; items: Service[] };
/** [colour, word]. Nothing measured is never called good. */
export const stateOf = (s: Service): [string, string] => !s.configured ? ['gray', 'No key'] : s.alert ? ['red', `Fails: ${s.failsInRow} in a row`] : s.failsInRow ? ['amber', 'The last call failed'] : s.lastOk ? ['mint', 'Works'] : ['gray', 'Not used yet'];
export const ago = (t: number | null | undefined, now: number): string => {
  if (!t) return '—'; const m = Math.max(0, Math.floor((now - t) / 60_000));
  return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.floor(m / 60)} h ago` : `${Math.floor(m / 1440)} days ago`.replace(/^1 days/, '1 day');
};
