/** The Social engines page of the admin (owner, 26 Dec): what its choices mean in the settings that exist already. Pure, tested in test/enginesDesk.test.ts.
 *  Nothing is stored here: an engine's switch is features.<engine>, who may use it is the Feature Center's rule, its own values and how it runs are defaults.social.…,
 *  and "only the owner account" is the switch in the owner's own group of settings (role:owner). */
import { ENGINE_GROUPS as FIRST, type EngineRow } from './engineList';
import { LIVE_GROUPS } from './engineListLive';
import { whoLine, type Rule } from './newParts';
import { getAt, historyOf, withValue, type LayerHist, type OneChange } from './settingHistory';

export type Engine = EngineRow & { group: string };
export const ENGINE_GROUPS: [string, EngineRow[]][] = [...FIRST, ...LIVE_GROUPS];
export const ENGINES: Engine[] = ENGINE_GROUPS.flatMap(([group, rows]) => rows.map(r => ({ ...r, group })));
export const KEYS = ENGINES.map(e => e.k);
export const OWNER = 'role:owner';
type Layer = Record<string, unknown>;
export type Layers = Record<string, Layer>;
export const own = (name: string) => `defaults.social.${name}`;
const isOn = (l: Layer | undefined, k: string) => getAt(l ?? {}, `features.${k}`) === true;
/** On for the owner's account only: off for everybody, on in the owner's own group. */
export const ownerOnly = (ls: Layers, k: string, on: boolean): boolean => !on && isOn(ls[OWNER], k);

/** Who may use it, as one choice. `hand`: limits this list has no word for; they are set under "More choices". */
export type WhoPick = 'all' | 'paid' | 'staff' | 'owner' | 'hand';
export const WHO: [WhoPick, string][] = [['all', 'Everyone'], ['paid', 'Paid plans only'], ['staff', 'Our staff only'], ['owner', 'Only the owner account']];
/** What in a rule leaves somebody out. The youngest age has its own choice, and the rest of a rule (limits, what people may switch off) is not about who. */
const NARROW = ['audience', 'plans', 'platforms', 'regions', 'notRegions', 'cities', 'notCities', 'bizCategories', 'notBizCategories', 'bizIds', 'notBizIds', 'status', 'enabled', 'modes'];
const rest = (r: Rule): Rule => Object.fromEntries(Object.entries(r).filter(([k]) => !NARROW.includes(k)));
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
export function whoPick(rule: Rule | undefined, onlyOwner: boolean): WhoPick {
  const r = rule ?? {}, narrow = Object.fromEntries(Object.entries(r).filter(([k]) => NARROW.includes(k)));
  if (onlyOwner) return 'owner';
  return !Object.keys(narrow).length ? 'all' : same(narrow, { audience: { freePlan: false } }) ? 'paid' : same(narrow, { status: 'testing' }) ? 'staff' : 'hand';
}
/** The rule for one of the choices; the youngest age and what is not about people stay. */
export const ruleFor = (pick: WhoPick, old: Rule): Rule => pick === 'hand' ? old : { ...rest(old), ...(pick === 'paid' ? { audience: { freePlan: false } } : pick === 'staff' ? { status: 'testing' } : {}) };
export const teens = (e: Engine, rule: Rule | undefined): boolean => !e.adults && !((rule?.minAge ?? 0) >= 18);
export const ruleTeens = (old: Rule, allowed: boolean): Rule => { const { minAge: _a, ...r } = old; return allowed ? r : { ...r, minAge: 18 }; };

export type Run = 'full' | 'save' | 'still';
export const RUNS: [Run, string][] = [['full', 'Full speed'], ['save', 'Power saver'], ['still', 'Frozen']];
const names = (l: Layer | undefined, k: string): string[] => { const v = getAt(l ?? {}, own(k)); return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : []; };
export const runNow = (base: Layer | undefined, k: string): Run => names(base, 'enginesStill').includes(k) ? 'still' : names(base, 'enginesSave').includes(k) ? 'save' : 'full';
/** The settings with this engine in the list of its choice, and in no other. */
export function withRun<T extends Layer>(base: T, k: string, run: Run): T {
  let out = base;
  for (const [list, mine] of [['enginesSave', 'save'], ['enginesStill', 'still']] as const) {
    const was = names(out, list), now = [...was.filter(x => x !== k), ...(run === mine ? [k] : [])].sort((a, b) => KEYS.indexOf(a) - KEYS.indexOf(b));
    if (!same(was, now)) out = withValue(out, own(list), now.length ? now : undefined);
  }
  return out;
}
/** On or off for several engines in one save; what an engine needs comes on with it. */
export const withMany = <T extends Layer>(base: T, keys: string[], on: boolean, needs: (k: string) => string[]): T =>
  (on ? [...new Set(keys.flatMap(k => [k, ...needs(k)]))] : keys).reduce((l, k) => withValue(l, ['features', k], on), base);
/** The engine's own values back to what they are without the admin, and at full speed. */
export const withoutOwn = <T extends Layer>(base: T, e: Engine): T => withRun(e.own.reduce((l, s) => withValue(l, own(s), undefined), base), e.k, 'full');

export type Seen = 'member' | 'paid' | 'staff' | 'owner' | 'teen';
export const SEEN: [Seen, string][] = [['member', 'A member, free plan'], ['paid', 'A member with a paid plan'], ['staff', 'Our staff'], ['owner', 'The owner account'], ['teen', 'Somebody under 18']];
export type State = { on: boolean; onlyOwner: boolean; rule?: Rule; /** the switches it needs that are off, by name */ waits: string[]; /** share of the people, when a rollout runs */ pct?: number | null; hold?: boolean };
/** Why this kind of person doesn't have the engine, in the order the server asks; '' = they have it. Places and single accounts are only named: they differ from person to person. */
export function whyNot(e: Engine, s: State, as: Seen): string {
  if (!s.on && !(s.onlyOwner && as === 'owner')) return s.onlyOwner ? 'Only the owner account' : 'Off';
  if (s.hold) return 'Stopped by hand'; if (s.waits.length) return `Waits for ${s.waits.join(', ')}`;
  const r = s.rule ?? {}, a = r.audience ?? {}; if (as === 'teen' && !teens(e, r)) return 'Not for under 18s';
  if (r.enabled === false || (r.status && !['active', 'testing', 'ready', 'approved'].includes(String(r.status)))) return 'Closed';
  if (r.status && r.status !== 'active' && as !== 'staff' && as !== 'owner') return 'Our staff only';
  if (as === 'paid' ? a.paidPlan === false : a.freePlan === false) return as === 'paid' ? 'Not for paid plans' : 'Paid plans only';
  if (typeof s.pct === 'number' && s.pct < 100) return `${s.pct} % of the people have it`;
  return r.regions || r.notRegions || r.cities || r.notCities ? 'Only in some places' : '';
}
/** Who has it, in words. The youngest age is said by its own choice; a limit this list has no word for is still said to be there. */
export const lineFor = (pick: WhoPick, rule: Rule | undefined): string => { if (pick !== 'hand') return WHO.find(w => w[0] === pick)![1]; const { minAge: _a, ...r } = rule ?? {}; const l = whoLine(r); return l === 'Everyone' ? 'Limited in Switch desk' : l; };

/** Search by name, line and group. */
export const finds = (q: string, e: Engine, name: string, line: string): boolean => { const t = q.trim().toLowerCase(); return !t || t.split(/\s+/).every(w => `${name} ${line} ${e.group}`.toLowerCase().includes(w)); };

/** Every saved change of an engine's switch, values or running, newest first. */
export type LogRow = OneChange & { path: string; k: string };
export function engineLog(hist: LayerHist[]): LogRow[] {
  const paths = ENGINES.flatMap(e => [[`features.${e.k}`, e.k], ...e.own.map(s => [own(s), e.k])]).concat([[own('enginesSave'), ''], [own('enginesStill'), '']]);
  return paths.flatMap(([path, k]) => historyOf(hist, path).map(c => ({ ...c, path, k }))).sort((a, b) => b.version - a.version);
}

/** The page's settings as text, to keep or to bring to another copy of LoopVib: what is set, nothing else. */
export type Kept = Record<string, { on?: boolean; run?: Run; rule?: Rule; own?: Record<string, unknown> }>;
export function asText(base: Layer | undefined, rules: Record<string, Rule | undefined>): string {
  const out: Kept = {};
  for (const e of ENGINES) { const v = getAt(base ?? {}, `features.${e.k}`), run = runNow(base, e.k), rule = rules[e.k] ?? {}; const mine = Object.fromEntries(e.own.map(s => [s, getAt(base ?? {}, own(s))]).filter(([, x]) => x !== undefined));
    out[e.k] = { on: v === true, ...(run !== 'full' ? { run } : {}), ...(Object.keys(rule).length ? { rule } : {}), ...(Object.keys(mine).length ? { own: mine } : {}) }; }
  return JSON.stringify({ socialEngines: out }, null, 1);
}
/** Reads such a text. `ok` says whether a value may be set (the settings form's own check). What it doesn't know is counted and left out; null = not such a text. */
export function fromText(text: string, ok: (path: string, v: unknown) => boolean): { kept: Kept; left: number } | null {
  let j: unknown; try { j = JSON.parse(text); } catch { return null; }
  const all = (j as { socialEngines?: unknown } | null)?.socialEngines; if (!all || typeof all !== 'object' || Array.isArray(all)) return null; let left = 0; const kept: Kept = {};
  for (const [k, raw] of Object.entries(all as Record<string, unknown>)) { const e = ENGINES.find(x => x.k === k); if (!e || !raw || typeof raw !== 'object') { left++; continue; } const r = raw as Kept[string]; const it: Kept[string] = {};
    if (typeof r.on === 'boolean') it.on = r.on; if (r.run && !e.calm && RUNS.some(x => x[0] === r.run)) it.run = r.run; if (r.rule && typeof r.rule === 'object' && !Array.isArray(r.rule)) it.rule = r.rule;
    for (const [s, v] of Object.entries(r.own ?? {})) if (e.own.includes(s) && ok(own(s), v)) (it.own ??= {})[s] = v; else left++; kept[k] = it; }
  return Object.keys(kept).length ? { kept, left } : null;
}
/** The settings with a text's switches, values and running in them. Rules are saved one by one, by the Feature Center. */
export function withKept<T extends Layer>(base: T, kept: Kept): T {
  let out = base;
  for (const e of ENGINES) { const it = kept[e.k]; if (!it) continue; if (it.on !== undefined) out = withValue(out, ['features', e.k], it.on); out = withoutOwn(out, e); for (const [s, v] of Object.entries(it.own ?? {})) out = withValue(out, own(s), v); if (it.run) out = withRun(out, e.k, it.run); }
  return out;
}
