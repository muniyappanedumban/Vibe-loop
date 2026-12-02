// R113 batch 4: campaign version history (vibeloop8 bb793dc78: GET /business/campaigns/{id}/versions → newest first
// [{action, note, by, at, snapshot}], one full campaign snapshot per step). Pure: what changed between two consecutive snapshots,
// field by field, changed fields only. Money is integer paise (shown in rupees), dates are epoch ms (shown in IST).
export interface Version { action: string; note: string; by: string; at: number; snapshot: Record<string, unknown> | null }
export interface Change { field: string; label: string; kind: 'added' | 'removed' | 'changed'; before: string; after: string }

const MONEY = new Set(['budget', 'dailyCap', 'cpmRate', 'spent', 'remaining', 'refunded', 'amount', 'bid', 'minBudget']);
const isDate = (k: string) => k === 'at' || /At$/.test(k);
const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 });
const ist = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);

/** "targeting.ageMin" → "Targeting · age min" */
export const label = (path: string) => path.split('.').map((p, i) => { const w = p.replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/_/g, ' ').toLowerCase(); return i ? w : w[0].toUpperCase() + w.slice(1); }).join(' · ');

/** One value, readable: paise → rupees, ms → IST, arrays listed (objects in them counted), objects summarised. */
export function show(path: string, v: unknown): string {
  const k = path.slice(path.lastIndexOf('.') + 1);
  if (v === null || v === undefined || v === '') return '—';
  if (typeof v === 'number' && MONEY.has(k)) return inr.format(v / 100);
  if (typeof v === 'number' && isDate(k)) return `${ist.format(v)} IST`;
  if (typeof v === 'boolean') return v ? 'Yes' : 'No';
  if (Array.isArray(v)) { if (!v.length) return 'none'; return v.every(x => x === null || typeof x !== 'object') ? v.map(String).join(', ') : `${v.length} item${v.length === 1 ? '' : 's'}`; }
  if (isObj(v)) { const ks = Object.keys(v); return ks.length ? ks.map(x => `${label(x).toLowerCase()}: ${show(x, v[x])}`).join('; ') : 'none'; }
  return String(v);
}

// Nested objects (targeting, creative…) are compared field by field; arrays and other leaves as a whole.
function flat(o: Record<string, unknown>, pre = '', out: Record<string, unknown> = {}) {
  for (const [k, v] of Object.entries(o)) { const p = pre ? `${pre}.${k}` : k; if (isObj(v) && Object.keys(v).length) flat(v, p, out); else out[p] = v; }
  return out;
}
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const empty = (v: unknown) => v === undefined || v === null;

/** Changed fields only, in the newer snapshot's field order (removed ones last). No older snapshot → nothing to compare. */
export function diffSnapshots(older: Record<string, unknown> | null | undefined, newer: Record<string, unknown> | null | undefined): Change[] {
  if (!isObj(older) || !isObj(newer)) return [];
  const a = flat(older), b = flat(newer); const out: Change[] = [];
  for (const k of [...Object.keys(b), ...Object.keys(a).filter(x => !(x in b))]) {
    if (same(a[k], b[k])) continue;
    const kind = empty(a[k]) ? 'added' : empty(b[k]) ? 'removed' : 'changed';
    if (kind === 'added' && empty(b[k])) continue;
    out.push({ field: k, label: label(k), kind, before: show(k, a[k]), after: show(k, b[k]) });
  }
  return out;
}

/** Newest-first list → each step paired with its changes against the next (older) entry; the oldest has none to compare. */
export const withDiffs = (vs: Version[]) => vs.map((v, i) => ({ ...v, changes: i + 1 < vs.length ? diffSnapshots(vs[i + 1].snapshot, v.snapshot) : null }));
