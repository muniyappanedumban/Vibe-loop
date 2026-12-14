/** Settings tools (R67): who a change is for, one switch in a layer, and the list of what a draft changes. No screen code here. */
export type Layer = { features?: Record<string, boolean>; [k: string]: unknown };
export const WHO = [['base', 'Everyone'], ['user', 'One person'], ['role', 'A role'], ['city', 'A city'], ['device', 'A kind of phone']] as const;
export type WhoKind = typeof WHO[number][0];
export const DEVICES = [['android', 'Android'], ['ios', 'iPhone'], ['web', 'Web']] as const;

/** The server's name for the group, or null while what was typed cannot be one. A city is typed as people write it ("Navi Mumbai"). */
export function layerKey(kind: WhoKind, raw: string): string | null {
  const v = raw.trim();
  if (kind === 'base') return 'base';
  if (kind === 'user') return /^[A-Za-z0-9_]{2,40}$/.test(v) ? 'user:' + v : null;
  if (kind === 'role') { const r = v.toLowerCase().replace(/[\s-]+/g, '_'); return /^[a-z_]{2,30}$/.test(r) ? 'role:' + r : null; }
  if (kind === 'city') { const c = v.toLowerCase().replace(/\s+/g, '-'); return /^[a-z0-9-]{2,40}$/.test(c) ? 'city:' + c : null; }
  return DEVICES.some(d => d[0] === v) ? 'device:' + v : null;
}

/** One switch set in a copy of the layer: true, false, or null to leave it to the wider settings again. */
export function withSwitch(layer: Layer, key: string, v: boolean | null): Layer {
  const f = { ...(layer.features ?? {}) };
  if (v === null) delete f[key]; else f[key] = v;
  const out: Layer = { ...layer, features: f };
  if (!Object.keys(f).length) delete out.features;
  return out;
}

export type Change = { key: string; was: boolean | null; now: boolean | null };
/** What publishing the draft would change, switch by switch, in name order. */
export function changes(live: Layer, draft: Layer): Change[] {
  const a = live.features ?? {}, b = draft.features ?? {};
  return [...new Set([...Object.keys(a), ...Object.keys(b)])].sort()
    .map(key => ({ key, was: key in a ? a[key] : null, now: key in b ? b[key] : null })).filter(c => c.was !== c.now);
}
export const say = (v: boolean | null) => v === null ? 'not set here' : v ? 'on' : 'off';

/** A person's own layer can only switch things off (server rule): the first switch that breaks it, or null. */
export const personProblem = (key: string, draft: Layer): string | null =>
  key.startsWith('user:') ? Object.entries(draft.features ?? {}).find(([, v]) => v !== false)?.[0] ?? null : null;
