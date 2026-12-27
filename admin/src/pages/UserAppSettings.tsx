/* User App Settings + All switches. Uses the shared layer editor from App.tsx (via KIT) so every save goes through
   PUT /admin/config/{layer}: server-validated, bumps the config version and writes the audit log. */
import { Off } from '../TurnOn';
import { alone, flipAll, flipOne } from '../bulkPick';
import { PermCtx } from '../permCtx';
import { LaunchSign, useLaunchSigns } from './LaunchSign';
import { useContext, useEffect, useState } from 'react';
import { codeWord } from '../plainWords';
import type { ReactNode } from 'react';
import { KIT } from '../App';
import { Dialog } from '../Dialog';
import { SettingHistory } from './SettingsCompare';
import { nameSwitches, plainChoice, plainHelp, plainLabel } from '../plainWords';
import { api, useApi } from '../api';
import { Icon } from '../icons';
import { featureKeys, featureOn, offNeeds, onNeedsMe, toggleNote, isGameSwitch, DEAD, deadNote, type RegRow } from '../switchState';
import { differing, matrix, scopes } from '../controlMatrix';
import { keyWords, switchMatches, switchRank, switchWords, type About } from '../easyAdmin';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type J = any;
export type Setting = { path: string; module: 'glow' | 'hush' | 'global'; label: string; type: 'bool' | 'int' | 'enum' | 'multi' | 'str' | 'version'; default: J;
  enforced: boolean; help: string; min?: number; max?: number; options?: J[]; maxLen?: number };
type Schema = { settings: Setting[] };

const getP = (o: J, p: string) => p.split('.').reduce((a, k) => (a && typeof a === 'object' ? a[k] : undefined), o);
const setP = (o: J, p: string, v: J) => { const ks = p.split('.'); let d = o; for (const k of ks.slice(0, -1)) { if (!d[k] || typeof d[k] !== 'object') d[k] = {}; d = d[k]; } d[ks[ks.length - 1]] = v; };
const delP = (o: J, p: string) => {
  const ks = p.split('.'); const chain: J[] = [o]; let d = o;
  for (const k of ks.slice(0, -1)) { if (!d?.[k]) return; d = d[k]; chain.push(d); }
  delete d[ks[ks.length - 1]];
  for (let i = ks.length - 2; i >= 0; i--) if (Object.keys(chain[i + 1]).length === 0) delete chain[i][ks[i]]; else break;
};
const baseFromSchema = (ss: Setting[]) => { const o: J = {}; for (const s of ss) setP(o, s.path, s.default); return o; };

/** Mirrors backend/app/user_app.py check_value so the admin sees problems before saving (the server re-validates). */
export function checkValue(s: Setting, v: J): string | null {
  switch (s.type) {
    case 'bool': return typeof v === 'boolean' ? null : 'Must be on/off';
    case 'int': return Number.isInteger(v) && v >= s.min! && v <= s.max! ? null : `Whole number ${s.min}–${s.max}`;
    case 'enum': return s.options!.includes(v) ? null : 'Pick an option';
    case 'multi': return Array.isArray(v) && v.every(x => s.options!.includes(x)) ? null : 'Pick from the list';
    case 'str': return typeof v === 'string' && v.length <= (s.maxLen ?? 200) ? null : `At most ${s.maxLen ?? 200} characters`;
    case 'version': return typeof v === 'string' && /^\d+\.\d+\.\d+$/.test(v) && v.length <= 20 ? null : 'Use 1.2.3';
  }
}

const MOD_LABEL = { glow: 'Glow', hush: 'Hush', global: 'Whole app' } as const;

export function SettingRow({ s, eff, draft, upd, disabled }: { s: Setting; eff: J; draft: J; upd: (f: (d: J) => void) => void; disabled: boolean }) {
  const { Toggle, Pill } = KIT; const note = s.help ? plainHelp(s.help, s.path) : '';
  const v = getP(eff, s.path); const set = getP(draft, s.path) !== undefined; const err = set ? checkValue(s, getP(draft, s.path)) : null;
  const put = (x: J) => upd(d => setP(d, s.path, x));
  let input: ReactNode;
  if (s.type === 'bool') input = <Toggle label={s.label} on={!!v} disabled={disabled} onClick={() => put(!v)} />;
  else if (s.type === 'int') input = <input type="number" aria-label={s.label} disabled={disabled} min={s.min} max={s.max} step={1} value={v ?? ''} onChange={ev => put(ev.target.value === '' ? 0 : Number(ev.target.value))} />;
  else if (s.type === 'enum') input = <select aria-label={s.label} disabled={disabled} value={String(v)} onChange={ev => put(typeof s.options![0] === 'number' ? Number(ev.target.value) : ev.target.value)}>{s.options!.map(o => <option key={o} value={String(o)}>{plainChoice(o)}</option>)}</select>;
  else if (s.type === 'multi') input = <div className="row" style={{ flexWrap: 'wrap', gap: 6, maxWidth: 520 }}>
    {s.options!.map(o => { const on = (v ?? []).includes(o); return <button key={o} type="button" disabled={disabled} className={'chip lchip' + (on ? ' on' : '')} style={{ opacity: on ? 1 : 0.45, paddingRight: 12 }}
      aria-pressed={on} onClick={() => put([...((v ?? []) as J[]).filter(x => x !== o && s.options!.includes(x)), ...(on ? [] : [o])])}>{plainChoice(o)}</button>; })}
    <button type="button" className="linkbtn" disabled={disabled} onClick={() => put([...s.options!])}>all</button><button type="button" className="linkbtn" disabled={disabled} onClick={() => put([])}>none</button></div>;
  else input = <input aria-label={s.label} disabled={disabled} value={v ?? ''} maxLength={s.maxLen ?? 20} placeholder={s.type === 'version' ? '1.2.3' : ''} onChange={ev => put(ev.target.value)} />;
  return <div className="frow" data-setting={s.path}>
    <div className="grow"><b title={s.path}>{s.label}</b>{note && <small style={{ display: 'block' }}>{note}</small>}
      {err && <small style={{ display: 'block', color: '#d33' }} role="alert">{err}</small>}</div>
    {s.enforced ? <Pill tone="mint">Checked by the server</Pill> : <Pill tone="gray">Starting value</Pill>}
    {set ? <Pill tone="violet">Changed here</Pill> : <Pill tone="gray">Normal setting</Pill>}
    {set && <button className="iconbtn sm" aria-label={`Put ${s.label} back to normal`} title="Put back to normal" onClick={() => upd(d => delP(d, s.path))}><Icon name="x" size={13} /></button>}
    {input}
  </div>;
}

function DefaultLanguage() {
  const langs = useApi<{ available: string[]; default: string }>('/admin/languages');
  const [msg, setMsg] = useState('');
  if (!langs.data) return langs.error ? <Off r={langs} /> : <p className="muted" role="status">Loading…</p>;
  return <div className="frow" data-setting="languages.default"><div className="grow"><b>Language the app starts in</b><small style={{ display: 'block' }}>For the whole app. Saved at once and kept in the history.</small>{msg && <small style={{ display: 'block' }}>{msg}</small>}</div>
    <KIT.Pill tone="gray">whole app</KIT.Pill>
    <select aria-label="Default language" value={langs.data.default} onChange={ev => api('/admin/languages', { method: 'PUT', body: { ...langs.data, default: ev.target.value } }).then(() => { setMsg('Saved successfully.'); langs.reload(); }, e => setMsg((e as Error).message))}>
      {langs.data.available.map(l => <option key={l} value={l}>{codeWord(l)}</option>)}</select></div>;
}

export function UserAppSettingsPage() {
  const { useLayerEditor, LayerBar, Gate, Card, Search, cfgMerge } = KIT;
  const e = useLayerEditor();
  const schema = useApi<Schema>('/admin/user-app/schema'); const fc = useApi<{ items: About[] }>('/admin/features/center');
  const [mod, setMod] = useState<'glow' | 'hush' | 'global'>('glow');
  const link = () => new URLSearchParams(location.hash.split('?')[1] ?? '').get('q') ?? '';      // #/userapp?q=…: one setting, from the Find helper
  const [q, setQ] = useState(link); useEffect(() => { const f = () => { if (location.hash.startsWith('#/userapp')) setQ(link()); }; addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  return <Gate rs={[...e.rs, schema]}>{() => {
    nameSwitches(fc.data?.items ?? []); const ss = schema.data!.settings.map(s => ({ ...s, label: plainLabel(s.label, s.path) }));
    const eff = cfgMerge(cfgMerge(baseFromSchema(ss), e.inherited), e.draft);
    const errs = ss.filter(s => getP(e.draft, s.path) !== undefined && checkValue(s, getP(e.draft, s.path)));
    const t = q.trim().toLowerCase();
    const rows = ss.filter(s => (t ? true : s.module === mod) && (s.label + ' ' + s.path + ' ' + s.help).toLowerCase().includes(t));
    if (t) { const first = (s: Setting) => s.label.toLowerCase().split(/[^a-z0-9]+/).some(x => x.startsWith(t.split(/\s+/)[0])) ? 0 : 1; rows.sort((a, b) => first(a) - first(b)); }      // a word of the name first
    return <>
      <LayerBar e={e} note="What people start with, and the limits, in Glow, Hush and the whole app. “Checked by the server” holds for everyone. “Starting value” is what a new person begins with and may change. Nothing changes until you press Save." />
      {errs.length > 0 && <div className="errbox" role="alert">{errs.length} value{errs.length > 1 ? 's' : ''} cannot be saved as written. Fix: {errs.map(s => s.label).join(', ')}</div>}
      <Card title={t ? `Search · ${rows.length}` : `${MOD_LABEL[mod]} settings · ${rows.length}`} extra={<div className="row">
        <div className="tabs">{(['glow', 'hush', 'global'] as const).map(m => <button key={m} className={mod === m && !t ? 'on' : ''} aria-pressed={!!(mod === m && !t)} onClick={() => { setMod(m); setQ(''); }}>{MOD_LABEL[m]}</button>)}</div>
        <Search v={q} set={setQ} ph="Search settings by name…" /></div>}>
        {e.isLang && <div className="notready"><Icon name="key" size={16} /><span>A language can’t change settings. Pick everyone, a zone or a plan above.</span></div>}
        {rows.map(s => <SettingRow key={s.path} s={s} eff={eff} draft={e.draft} upd={e.upd} disabled={e.isLang} />)}
        {!t && mod === 'global' && <DefaultLanguage />}
      </Card>
      <p className="note">On/off switches for each feature are in <a className="link" href="#/switches">All switches</a>.</p>
    </>;
  }}</Gate>;
}

/* ---------- All switches ---------- */
const HUSH_SCREENS = new Set(['Chats', 'Friends', 'Vibes', 'Towns', 'ChatMe', 'ChatThread', 'ChatRoom', 'NewChat', 'ShareToChat', 'ChatSearch', 'Starred', 'MyCode', 'StatusCompose', 'StatusView', 'CreateTown', 'TownRoom', 'ChatSecurity', 'BubbleMojiGallery']);
const HUSH_FEATS = new Set(['statuses', 'towns', 'viewOnce', 'sendLater', 'polls', 'fadeChat', 'chatLock', 'readReceipts', 'typing', 'voiceNotes', 'calls', 'e2ee', 'snaps', 'chatMedia', 'moodMedia', 'hushSettings', 'realtime']);
const GLOW_FEATS = new Set(['payouts', 'paidLoops', 'live', 'storyViewers', 'followRequests', 'liveCamera', 'subscriptions', 'store', 'tips', 'ads', 'blog', 'news', 'productReviews', 'vouches', 'lenses', 'autoEdit', 'miniVote', 'pin3', 'saveStack', 'loveTrail']);
type Mod = 'glow' | 'hush' | 'platform';
const featMod = (k: string, desc = ''): Mod => HUSH_FEATS.has(k) || desc.startsWith('Hush') ? 'hush' : GLOW_FEATS.has(k) || desc.startsWith('Glow') ? 'glow' : 'platform';

const PAGE = 50;      // the list grows by this many; the buttons for many at once act on what is on the screen, never on rows nobody has seen
export function AllSwitchesPage() {
  const { useLayerEditor, LayerBar, Gate, Card, Pill, Toggle, Search, FEATURE_KEYS, FEATURE_DESC, SCREEN_KEYS, SCREEN_DESC } = KIT;
  const e = useLayerEditor();
  const reg = useApi<RegRow[]>('/admin/features/registry');      // the server's defaults and every key it knows (J3 F1/F2)
  const fc = useApi<{ items: About[] }>('/admin/features/center');      // plain names and what people notice; the list still works without it
  const [q, setQ] = useState('');
  const [mod, setMod] = useState<'all' | 'games' | Mod>('all'); const [view, setView] = useState<'list' | 'matrix'>('list'); const [onlyDiff, setOnlyDiff] = useState(false); const [most, setMost] = useState({ of: '', n: PAGE }); const { signs } = useLaunchSigns();
  const canPick = useContext(PermCtx)?.tools?.bulk === true; const [pick, setPick] = useState<string[]>([]);
  const [hist, setHist] = useState<{ path: string; name: string } | null>(null);      // UX 46: one switch's history, in a window
  return <>{hist ? <Dialog backClassName="drawer-wrap" className="drawer" label={`History: ${hist.name}`} onClose={() => setHist(null)}>
    <header className="drawer-h"><b>History · {hist.name}</b><button className="iconbtn sm" aria-label="Close" onClick={() => setHist(null)}><Icon name="x" size={14} /></button></header>
    <p className="small muted">For {e.layer === 'base' ? 'everyone' : e.layer}. Save or discard your unsaved changes first: Undo saves at once.</p>
    <SettingHistory layer={e.layer} path={hist.path} /></Dialog> : null}<Gate rs={[...e.rs, reg]}>{() => {
    const t = q.trim().toLowerCase();
    type Row = { sec: 'features' | 'screens'; k: string; desc: string; mod: Mod };
    const all: Row[] = [
      ...featureKeys(FEATURE_KEYS as readonly string[], reg.data).map(k => ({ sec: 'features' as const, k, desc: FEATURE_DESC[k] ?? '', mod: featMod(k, FEATURE_DESC[k]) })),
      ...(SCREEN_KEYS as readonly string[]).map(k => ({ sec: 'screens' as const, k, desc: SCREEN_DESC[k] ?? '', mod: (HUSH_SCREENS.has(k) ? 'hush' : 'glow') as Mod })),
    ];
    const about = Object.fromEntries((fc.data?.items ?? []).map(i => [i.id, i]));
    const words = (r: Row) => r.sec === 'features' ? switchWords(r.k, about[r.k], FEATURE_DESC[r.k]) : { name: r.desc || r.k, notice: '', place: '', described: !!r.desc };
    const rows = all.filter(r => (mod === 'all' || (mod === 'games' ? isGameSwitch(r.k) : r.mod === mod)) && switchMatches(t, `${r.sec}.${r.k}`, words(r), r.mod));
    if (t) rows.sort((a, b) => switchRank(t, words(a)) - switchRank(t, words(b)));      // name matches first; the sort is stable, so the rest keeps its order
    const list = `${mod}|${t}|${view}|${onlyDiff}`, limit = most.of === list ? most.n : PAGE; const seen = rows.slice(0, limit);
    const moreBtn = (all: number) => all > limit ? <button className="btn sm ghost mt" onClick={() => setMost({ of: list, n: limit + PAGE })}>Show {Math.min(PAGE, all - limit)} more ({all - limit} left)</button> : null;
    const isOn = (r: Row) => r.sec === 'features' ? featureOn(e.eff.features?.[r.k], r.k, reg.data) : e.eff[r.sec]?.[r.k] !== false;   // unset feature = registry default (OFF), never shown ON
    const free = (r: Row) => r.sec !== 'features' || !alone(r.k, reg.data), id = (r: Row) => `${r.sec}.${r.k}`; const picked = seen.filter(r => pick.includes(id(r)) && free(r)), these = picked.length ? picked : seen.filter(free), what = picked.length ? `the ${picked.length} chosen` : 'all shown';      // money, payouts, protection and Walk me home are switched one by one
    const bulk = (on: boolean) => e.upd(d => { for (const r of these) d[r.sec] = { ...(d[r.sec] ?? {}), [r.k]: on }; });
    const clear = () => e.upd(d => { for (const r of these) if (d[r.sec]) { delete d[r.sec][r.k]; if (!Object.keys(d[r.sec]).length) delete d[r.sec]; } });
    const off = rows.filter(r => !isOn(r)).length;
    const needs = (k: string) => offNeeds(k, reg.data ?? [], x => featureOn(e.eff.features?.[x], x, reg.data));      // turned on together with it
    const nameOf = (k: string) => switchWords(k, about[k], FEATURE_DESC[k]).name;
    /** UX 44: said the moment a switch is pressed: what is turned on with it, or what stops working without it. */
    const flipNote = (r: Row, to: boolean) => { if (r.sec !== 'features') return; const n = toggleNote(words(r).name, to, to ? needs(r.k).map(nameOf) : [], to ? [] : onNeedsMe(r.k, reg.data ?? [], x => featureOn(e.eff.features?.[x], x, reg.data)).map(nameOf));
      if (n) dispatchEvent(new CustomEvent('vl-said', { detail: n })); };
    if (view === 'matrix') {   // R135 §10: every switch against every scope, read-only; edit in the list view with the layer picked
      const layers = (e.lr.data?.layers ?? {}) as Record<string, Record<string, unknown>>; const cols = scopes(layers);
      const fk = rows.filter(r => r.sec === 'features').map(r => r.k), sk = rows.filter(r => r.sec === 'screens').map(r => r.k);
      const all2 = [...matrix(layers, 'features', fk, k => featureOn(undefined, k, reg.data)), ...matrix(layers, 'screens', sk, () => true)];
      const shown = onlyDiff ? differing(all2) : all2;
      return <Card title={`Control matrix · ${shown.length} switches × ${cols.length} scopes`} extra={<div className="row">
        <div className="tabs"><button onClick={() => setView('list')}>List</button><button className="on" aria-pressed={true}>Matrix</button></div>
        <label className="small"><input type="checkbox" checked={onlyDiff} onChange={ev => setOnlyDiff(ev.target.checked)} /> Only where a scope differs from base</label>
        <Search v={q} set={setQ} ph="Search switches…" /></div>}>
        <p className="small muted">What each scope itself sets: on, off, or blank (inherits). "Base" is everyone's default. Per-person choices live with each person and are not shown. To change a cell, open the list with that group picked.</p>
        <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Switch</th><th>Everyone gets</th>{cols.map(c => <th key={c}><a href={`#/switches?layer=${encodeURIComponent(c)}`} onClick={() => setView('list')}>{c}</a></th>)}</tr></thead><tbody>
          {shown.slice(0, limit).map(r => <tr key={r.sec + r.key}><td title={`${r.sec}.${r.key}`}>{keyWords(r.key)}</td><td>{r.effective ? 'on' : 'off'}</td>
            {r.cells.map((c, i) => <td key={i} className={c === 'off' ? 'red' : ''}>{c}</td>)}</tr>)}
        </tbody></table></div>{moreBtn(shown.length)}
        {!shown.length && <p className="empty">Nothing to show.</p>}
      </Card>;
    }
    return <>
      <p className="note">This page is for many switches at once, or for one place, plan or language. For one feature, with its reason and history, open the <a className="link" href="#/switchdesk">Switch desk</a>.</p>
      <div className="tabs" style={{ marginBottom: 8 }}><button className="on" aria-pressed={true}>List</button><button onClick={() => setView('matrix')}>Table: every place and plan</button></div>
      <LayerBar e={e} note="Every switch in one list. Nothing changes until you press Save: look over your changes first. The buttons below act on the rows you see. Every save is kept in the history." />
      <Card title={`All switches · ${seen.length} of ${rows.length} shown`} extra={<div className="row"><Pill tone="red">{off} off</Pill>
        <div className="tabs">{([['all', 'All'], ['glow', 'Glow'], ['hush', 'Hush'], ['platform', 'Platform'], ['games', 'Games']] as const).map(([k, l]) => <button key={k} className={mod === k ? 'on' : ''} aria-pressed={mod === k} onClick={() => setMod(k)}>{l}</button>)}</div>
        <Search v={q} set={setQ} ph="Search switches…" /></div>}>
        {e.isLang && <div className="notready"><Icon name="key" size={16} /><span>A language can’t change switches. Pick everyone, a zone or a plan above.</span></div>}
        <div className="row" style={{ marginBottom: 10 }}>
          <button className="btn sm ghost" disabled={e.isLang || !rows.length} onClick={() => bulk(true)}>Turn {what} on</button>
          <button className="btn sm danger" disabled={e.isLang || !rows.length} onClick={() => bulk(false)}>Turn {what} off</button>
          <button className="btn sm ghost" disabled={e.isLang || !rows.length} onClick={clear}>Put {what} back to normal</button>
          {canPick ? <button className="btn sm ghost" disabled={e.isLang} onClick={() => setPick(flipAll(picked.map(id), seen.filter(free).map(id)))}>{picked.length ? 'Choose none' : 'Choose all shown'}</button> : null}
          {seen.some(r => !free(r)) ? <span className="small muted">Money, payouts, what protects people and Walk me home are left out: switch those one by one.</span> : null}</div>
        {seen.map(r => { const on = isOn(r); const set = e.draft[r.sec] && r.k in e.draft[r.sec];
          return <div key={r.sec + r.k} className="frow" data-switch={`${r.sec}.${r.k}`}>
            {canPick && free(r) ? <input type="checkbox" aria-label={`Choose ${words(r).name}`} checked={pick.includes(id(r))} disabled={e.isLang} onChange={() => setPick(flipOne(pick, id(r)))} /> : null}<div className="grow"><b title={`${r.sec}.${r.k}`}>{words(r).name}</b>{words(r).notice ? <small>{words(r).notice}</small> : null}</div>
            {r.sec === 'features' ? <LaunchSign row={signs[r.k]} /> : null}
            <Pill tone={r.mod === 'hush' ? 'mint' : r.mod === 'glow' ? 'violet' : 'gray'}>{r.mod}</Pill>
            {set ? <Pill tone="violet">changed here</Pill> : <Pill tone="gray">normal setting</Pill>}
            <button className="btn sm ghost" disabled={e.dirty} title={e.dirty ? 'Save or discard first' : undefined} aria-label={`History of ${words(r).name}`} onClick={() => setHist({ path: `${r.sec}.${r.k}`, name: words(r).name })}>History</button>
            {set ? <button className="iconbtn sm" aria-label={`Put ${words(r).name} back to normal`} title="Put back to normal" onClick={() => e.upd(d => { delete d[r.sec][r.k]; if (!Object.keys(d[r.sec]).length) delete d[r.sec]; })}><Icon name="x" size={13} /></button> : null}
            {r.sec === 'features' && DEAD.has(r.k) ? <span title={deadNote(r.k)}><Pill tone="coral">not connected</Pill></span> : null}
            <Toggle label={`${r.sec}.${r.k}`} on={on} disabled={e.isLang || (r.sec === 'features' && DEAD.has(r.k))} onClick={() => { flipNote(r, !on); e.upd(d => { d[r.sec] = { ...(d[r.sec] ?? {}), [r.k]: !on, ...(on || r.sec !== 'features' ? {} : Object.fromEntries(needs(r.k).map(k => [k, true]))) }; }); }} /></div>; })}
        {moreBtn(rows.length)}
        {!rows.length && <p className="empty">No switch matches “{q}”.</p>}
      </Card>
    </>;
  }}</Gate></>;
}
