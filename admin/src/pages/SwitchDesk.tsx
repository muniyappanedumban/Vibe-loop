/* R44 Switch desk: one page per switch. It lists EVERY key the server knows (GET /admin/features/registry), so a new switch has an
   admin control the moment it exists (#375), and shows for the chosen one:
   - its master default and its Hush / Glow sides,
   - mode (on, off, read only, maintenance) with platforms and minimum app version where that is allowed,
   - a hold (safety, legal, parent),
   - whether a person may switch it for themselves (off unless allowed here),
   - the history of every change (who, when, why, before, after), any of which can be put back.
   A press changes at once (owner, 27 Dec: easy, no typed words): one Yes only for money, ads, protection or what stops with it; the server audits every change and Undo takes it back. Nothing here is hidden-only: the server enforces each setting. */
import { highImpact } from '../noted';
import { onNeedsMe } from '../switchState';
import { sure } from '../Ask';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, ApprovalPending, useApi } from '../api';
import { NewPartsCard } from './NewParts';
import { BulkPanel } from './BulkPanel';
import { LaunchSign, useLaunchSigns } from './LaunchSign';
import { RolloutCard, type Rollout } from './RolloutCard';
import { LocationRulesCard } from './LocationRulesCard';
import { WhoHasIt } from './WhoHasIt';
import { DEAD_FEATURES, NOT_BUILT } from '../deadSwitches';
import { KIT } from '../App';
import { MODE_WORDS, is3d, SWITCH_GROUPS, stateLine, switchFind, switchGroup, switchWords, type About, type SwitchGroup } from '../easyAdmin';
import { codeWord } from '../plainWords';
import { Off, pressOn, undoPress } from '../TurnOn';
import type { BulkAnswer } from '../bulkRun';

type Item = About & { notReady?: boolean; switchOn: boolean; mode?: string; hold?: { kind: string } | null; essential?: boolean; locked?: boolean };

type Reg = { key: string; module?: string; default?: boolean; sensitivity?: string; dependsOn?: string[]; sides?: string[] };
type Mode = { mode: string; platforms?: string[]; minAppVersion?: string; reason?: string; by?: string; at?: number };
type Hist = { kind: 'mode' | 'hold' | 'userToggle'; before: unknown; after: unknown; by: string; byHandle?: string; at: number; reason: string };
type View = {
  key: string; needsOff?: string[]; stopsWithIt?: string[]; registry: Reg; default: boolean; protected: boolean; clientLimitAllowed: boolean; sides: Record<string, string>;
  mode: Mode; sideModes: Record<string, Mode>; hold: { kind: string; reason: string } | null; rollout: Rollout | null;
  userToggle: boolean; history: Hist[];
};
const PAGE = 50;      // the list grows by this many, so the page opens fast
const MODES = ['on', 'off', 'read_only', 'maintenance'] as const;
/** What OFF does beyond hiding the screen, where it isn't obvious (server rules in flags_enforce, R90). */
const OFF_NOTE: Record<string, string> = {
  insights: 'Off also hides creators\' existing stats (the server refuses the stats routes), not only the Insights screen.',
  loops: 'Off stops new Loops and new activity in them; people can still leave, withdraw and read what they already have.',
  catalog: 'Off hides the Features catalogue for everyone.',
};
/** What somebody must know BEFORE turning a switch on. */
const ON_NOTE: Record<string, string> = { sealed: "Sealed encryption. Phones can't run it yet: turned on, nobody can send anything in Hush from the phone app. In a browser only text in encrypted chats is sent." };
const HOLDS = ['safety', 'legal', 'parent'] as const;
const PLATFORMS = ['android', 'ios', 'web'] as const;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const short = (x: unknown) => (x == null ? 'none' : typeof x === 'object' ? Object.entries(x as Record<string, unknown>)
  .filter(([k]) => !['by', 'at', 'reason', 'previous'].includes(k)).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : String(v)}`).join(' · ') : String(x));

export function SwitchDesk() {
  const { Card, Pill } = KIT;
  const list = useApi<Reg[] | { items?: Reg[] }>('/admin/features/registry'), reg = useMemo(() => (Array.isArray(list.data) ? list.data : list.data ? list.data.items ?? [] : null), [list.data]); const [q, setQ] = useState(''); const [key, setKey] = useState<string | null>(() => new URLSearchParams(location.hash.split('?')[1] ?? '').get('q'));      // the admin's search opens one switch
  const [v, setV] = useState<View | null>(null); const [err, setErr] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const [reason, setReason] = useState(''); const [busy, setBusy] = useState(false);
  const [many, setMany] = useState<string[] | null>(null);
  const [mode, setMode] = useState<string>('on'); const [pl, setPl] = useState<string[]>([]); const [minV, setMinV] = useState('');
  const load = useCallback(async (k: string) => {
    try { const x = await api<View>(`/admin/features/switch/${encodeURIComponent(k)}`); setV(x); setMode(x.mode.mode); setPl(x.mode.platforms ?? []); setMinV(x.mode.minAppVersion ?? ''); setErr(null); }
    catch (e) { setErr((e as Error).message); }
  }, []);
  useEffect(() => { if (key) load(key); }, [key, load]);
  const [about, setAbout] = useState<Record<string, Item>>({}); const [more, setMore] = useState(PAGE); const { signs, reload: reloadSigns } = useLaunchSigns(); const [unready, setUnready] = useState(false); const [flip, setFlip] = useState<string | null>(null); const [note, setNote] = useState<string | null>(null);      // plain names and what people notice, from the server's feature list
  const loadAbout = useCallback(() => api<{ items: Item[] }>('/admin/features/center').then(r => setAbout(Object.fromEntries((r.items ?? []).map(i => [i.id, i])))).catch(() => {}), []);
  useEffect(() => { if (!list.error) void loadAbout(); }, [loadAbout, list.error]);      // also when "Try again" was pressed
  const words = useCallback((k: string) => switchWords(k, about[k], KIT.FEATURE_DESC[k]), [about]);
  /** Registered, but nothing is built behind it or no screen uses it: kept out of the main list so nobody turns it on by mistake. */
  const notReady = useCallback((k: string) => about[k]?.notReady === true || DEAD_FEATURES.includes(k) || k in NOT_BUILT, [about]);
  const waiting = useMemo(() => (reg ?? []).filter(r => notReady(r.key)).length, [reg, notReady]);
  const [group, setGroup] = useState<SwitchGroup | '3d'>('all'); const groupOf = useCallback((k: string, module?: string) => switchGroup(k, (module && ['glow', 'hush'].includes(module) ? module : null) ?? about[k]?.place), [about]);
  const matched = useMemo(() => switchFind((reg ?? []).filter(r => notReady(r.key) === unready), q, words), [reg, q, words, notReady, unready]);
  const found = useMemo(() => group === 'all' ? matched : matched.filter(r => group === '3d' ? is3d(r.key, words(r.key).name) : groupOf(r.key, r.module) === group), [matched, group, groupOf, words]); const shown = found.slice(0, more);
  const offShown = shown.filter(r => about[r.key]?.switchOn === false && !about[r.key]?.essential).map(r => r.key).slice(0, 300);
  /** The big switch in the list: the feature's own switch for everyone. The server may send it to a second person. */
  const turn = async (k: string, on: boolean) => {
    const w = words(k), sens = (reg ?? []).find(r => r.key === k)?.sensitivity; setNote(null); setUndo(null);
    const kids = on ? [] : onNeedsMe(k, reg ?? [], x => about[x]?.switchOn === true).map(x => words(x).name);      // UX 44: what stops working with it
    const one = !on || k.startsWith('addons.') || k in ON_NOTE;      // off, an add-on, or one with a warning: only this switch changes
    if (one && (highImpact(sens) || kids.length || (on && k in ON_NOTE)) && !await sure(`Turn ${on ? 'on' : 'off'} ${w.name}?${on && ON_NOTE[k] ? ` ${ON_NOTE[k]}` : ''}${kids.length ? ` ${kids.join(', ')} ${kids.length === 1 ? 'needs' : 'need'} it and ${kids.length === 1 ? 'stops' : 'stop'} too.` : ''}`)) return;
    const flipOne = (to: boolean, reason: string) => api(`/admin/features/center/${encodeURIComponent(k)}/switch`, { method: 'PUT', body: { on: to, reason }, asked: true });
    setFlip(k);
    try {
      if (one) { await flipOne(on, `Switched ${on ? 'on' : 'off'} from Switch desk`); setNote(`${w.name} is ${on ? 'on' : 'off'}.`); setUndo(() => async () => { await flipOne(!on, 'Undo in Switch desk'); }); }
      else {
        const r = await pressOn(k, 'Switch desk'); if (!r) return; const id = r.undo;
        setNote(`${r.on ? `${w.name} is on.` : r.note ?? 'It was saved, but it is still off.'}${r.also?.length ? ` Also on, because it needs them: ${r.also.map(x => x.name).join(', ')}.` : ''}`); if (id) setUndo(() => async () => { await undoPress(id); });
      }
    } catch (e) { setNote(e instanceof ApprovalPending ? `${w.name}: sent. A second person must approve it in Approvals before it changes.` : `Not changed: ${(e as Error).message}`); }
    finally { await loadAbout(); reloadSigns(); if (key === k) await load(k); setFlip(null); }
  };
  const [undo, setUndo] = useState<(() => Promise<void>) | null>(null);
  const takeBack = async () => { if (!undo) return; setFlip('undo'); setUndo(null);
    try { await undo(); setNote('Put back as it was.'); } catch (e) { setNote(e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals.' : `Not put back: ${(e as Error).message}`); }
    finally { await loadAbout(); reloadSigns(); if (key) await load(key); setFlip(null); } };
  /** All that is shown, in one press: first the list with what stays off and why (turn_on.py decides both). */
  type Many = { on: { id: string; name: string; also: string[] }[]; left: { id: string; name: string; why: string }[]; undo?: string };
  const [all, setAll] = useState<Many | null>(null); const allUndo = useRef('');
  const askAll = async () => { setFlip('all'); setNote(null); setUndo(null);
    try { setAll(await api<Many>('/admin/turn-on-many', { method: 'POST', body: { keys: offShown, dryRun: true } })); } catch (e) { setNote(`Not changed: ${(e as Error).message}`); } finally { setFlip(null); } };
  const sendAll = async (keys: string[]): Promise<BulkAnswer> => {
    try { const r = await api<Many>('/admin/turn-on-many', { method: 'POST', body: { keys } }); allUndo.current = r.undo ?? ''; return { done: r.on.map(x => x.id), failed: Object.fromEntries(r.left.map(x => [x.id, x.why])) }; }
    catch (e) { if (e instanceof ApprovalPending) return { waits: 'Sent. A second person must approve it in Approvals before anything changes.' }; throw e; } };
  const undoAll = async (keys: string[]): Promise<BulkAnswer> => { const r = await undoPress(allUndo.current); return { done: keys.filter(k => !r.left.includes(k)), failed: Object.fromEntries(r.left.map(k => [k, 'Changed since by somebody'])) }; };
  const said = reason.trim().length >= 5 ? reason.trim() : 'Changed from Switch desk';      // a note is welcome, never asked for
  const run = async (f: () => Promise<unknown>, done: string) => {
    if (!key) return; setBusy(true); setMsg(null);
    try { await f(); setMsg(done); setReason(''); await load(key); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const [turnMany, setTurnMany] = useState<'on' | 'off' | null>(null);      // UX 50: the list first, then what stayed as it was, and why
  const sendMany = (m: 'on' | 'off') => async (keys: string[]) => {
    const r = await api<{ changed: string[]; unchanged: string[] }>('/admin/features/bulk', { method: 'POST', body: { keys, mode: m, reason: 'Changed together from Switch desk' } });
    return { done: r.changed, failed: Object.fromEntries(r.unchanged.map(k => [k, 'Already that way, or limited in another way'])) };
  };
  const body = (b: Record<string, unknown>) => ({ ...b, reason: said });

  const { Toggle } = KIT;
  return (
    <div className="grid">
      {key || q ? null : <p className="note">Hush, Glow, the websites, the web app and Ads Manager as a whole are turned on and off under Main switches on the <a className="link" href="#/dashboard">Main dashboard</a>.</p>}
      {key || q ? null : <NewPartsCard />}
      <Card title="Find a switch" extra={<a className="link" href="#/flags">Emergency stop →</a>}>
        <input className="easyfind" type="search" aria-label="Search switches" placeholder="Search by name, for example story, call, payment" value={q} onChange={e => { setQ(e.target.value); setMore(PAGE); }} />
        <div className="tabs" style={{ margin: '8px 0' }}><button className={unready ? '' : 'on'} aria-pressed={!unready} onClick={() => { setUnready(false); setMore(PAGE); }}>Ready to use</button>
          <button className={unready ? 'on' : ''} aria-pressed={unready} onClick={() => { setUnready(true); setMore(PAGE); }}>Not ready ({waiting})</button></div>
        <div><div className="tabs" role="group" aria-label="Part of LoopVib" style={{ margin: '0 0 8px', flexWrap: 'wrap' }}>{SWITCH_GROUPS.map(([g, n]) => <button key={g} className={group === g ? 'on' : ''} aria-pressed={group === g} onClick={() => { setGroup(g); setMore(PAGE); }}>{n} {g === 'all' ? matched.length : matched.filter(r => groupOf(r.key, r.module) === g).length}</button>)}<button className={group === '3d' ? 'on' : ''} aria-pressed={group === '3d'} onClick={() => { setGroup('3d'); setMore(PAGE); }}>3D and avatars {matched.filter(r => is3d(r.key, words(r.key).name)).length}</button></div></div>
        <p className="muted small">To change many at once, or for one place or plan, open <a className="link" href="#/switches">All switches</a>. A sign stands only beside a switch that can't work yet; press it to see what is missing. It comes from <a className="link" href="#/launch">Launch control</a>, where a test is recorded.</p>
        {unready ? <p className="muted small">These are not built yet, or no screen uses them. Turning one on changes nothing for people, so they have no switch here unless one is already on.</p> : null}
        <p className="muted small" role="status">{reg ? `${found.length} of ${reg.length - (unready ? reg.length - waiting : waiting)} switches` : list.error ? '' : 'Loading…'}{note ? ` · ${note}` : ''} {undo ? <button className="btn sm ghost" disabled={flip !== null} onClick={() => void takeBack()}>Undo</button> : null}</p>
        {!unready && offShown.length ? <button className="btn sm prism" disabled={flip !== null} onClick={() => void askAll()}>Turn on all shown ({offShown.length})</button> : null}
        {all ? <BulkPanel verb="Turn on" rows={[...all.on.map(x => ({ id: x.id, label: x.name, note: x.also.length ? `with ${x.also.join(', ')}` : undefined })), ...all.left.map(x => ({ id: x.id, label: x.name, no: x.why }))]} send={sendAll} undo={undoAll} note="Money, ads, protection and parts nobody has tried are turned on one by one."
          onClose={changed => { setAll(null); if (changed) { void loadAbout(); reloadSigns(); if (key) void load(key); } }} /> : null}
        {list.error ? <Off r={list} /> : null}{err && !v ? <p className="muted">{err}</p> : null}
        <ul className="easyrows">
          {shown.map(r => { const w = words(r.key); const it = about[r.key]; const picked = many ? many.includes(r.key) : r.key === key;
            return <li key={r.key} className={'easyrow' + (picked ? ' on' : '')}>
              {many ? <input type="checkbox" aria-label={`Choose ${w.name}`} checked={picked} onChange={() => setMany(picked ? many.filter(k => k !== r.key) : [...many, r.key])} /> : null}
              <button className="easyrow__text" onClick={() => { setKey(r.key); setMsg(null); }} aria-current={r.key === key ? 'true' : undefined}>
                <b>{w.name}</b><span>{w.notice || 'No description is written for this switch yet.'}</span>{it && !['On', 'Off'].includes(stateLine(it)) ? <small>{stateLine(it)}</small> : null}{signs[r.key]?.blocks ? <small>{signs[r.key].blocks}</small> : null}</button>
              <LaunchSign row={signs[r.key]} />
              {it && (!unready || it.switchOn) ? <span className="easyrow__sw"><Toggle on={it.switchOn} label={`${w.name}: turn ${it.switchOn ? 'off' : 'on'}`} disabled={flip !== null || !!it.essential} onClick={() => void turn(r.key, !it.switchOn)} /></span> : null}
            </li>; })}
        </ul>
        {found.length > shown.length ? <button className="btn sm ghost" onClick={() => setMore(more + PAGE)}>Show {Math.min(PAGE, found.length - shown.length)} more ({found.length - shown.length} left)</button> : null}
        <div className="row mt"><button className="btn sm ghost" onClick={() => setMany(many ? null : [])}>{many ? 'Stop choosing' : 'Change several at once'}</button>
          {many ? <><span className="small">{many.length} chosen</span>
            <button className="btn sm" disabled={busy || !many.length} onClick={() => setTurnMany('off')}>Turn off for everyone</button>
            <button className="btn sm ghost" disabled={busy || !many.length} onClick={() => setTurnMany('on')}>Remove the off</button></> : null}</div>
        {many ? <p className="muted small">Removing the off returns a switch to its normal setting. It doesn't turn on what is normally off.</p> : null}
        {turnMany && many ? <BulkPanel verb={turnMany === 'off' ? 'Turn off for everyone:' : 'Remove the off:'} rows={many.map(k => ({ id: k, label: words(k).name }))} send={sendMany(turnMany)} note="Each change is kept in the history."
          onClose={changed => { setTurnMany(null); if (changed) { setMany([]); void loadAbout(); reloadSigns(); if (key) void load(key); } }} /> : null}
      </Card>
      {v ? <>
        <Card title={words(v.key).name} extra={<span className="row">
          <Pill tone={v.mode.mode === 'on' ? 'mint' : 'amber'}>{v.mode.mode === 'on' ? 'No limit set' : MODE_WORDS[v.mode.mode] ?? v.mode.mode}</Pill>
          {v.hold ? <Pill tone="coral">stopped: {codeWord(v.hold.kind)}</Pill> : null}
          {v.protected ? <Pill tone="gray">always on</Pill> : null}</span>}>
          <p className="easyline"><b>What people notice:</b> {words(v.key).notice || 'No description is written for this switch yet.'}{words(v.key).place ? ` Found in: ${words(v.key).place}.` : ''} <code>{v.key}</code></p>
          <p className="muted">Normal setting: <b>{v.default ? 'ON' : 'OFF'}</b>. The big switch in the list turns it on or off for everyone. More choices can limit it for some places, phones or people.
            {v.registry.dependsOn?.length ? ` It needs: ${v.registry.dependsOn.map(k => words(k).name).join(', ')}.` : ''}{v.rollout?.state ? ` Step-by-step release: ${v.rollout.state} ${v.rollout.pct ?? ''}%.` : ''}</p>
          {ON_NOTE[v.key] ? <p className="small" role="alert"><b>Before you turn it on:</b> {ON_NOTE[v.key]}</p> : null}
          {v.needsOff?.length ? <p className="small" role="status"><b>Doesn’t work now:</b> it needs {v.needsOff.map(k => words(k).name).join(', ')}, and that is off.</p> : null}
          {v.stopsWithIt?.length ? <p className="small"><b>Turning it off also stops:</b> {v.stopsWithIt.map(k => words(k).name).join(', ')}.</p> : null}
          {OFF_NOTE[v.key] ? <p className="small"><b>When off:</b> {OFF_NOTE[v.key]}</p> : null}
          {Object.keys(v.sides).length ? <p className="muted">Sides: {Object.entries(v.sides).map(([s, k]) => <button key={k} className="btn sm ghost" onClick={() => setKey(k)}>{s === 'hush' ? 'Hush' : 'Glow'}: {MODE_WORDS[v.sideModes[s]?.mode ?? 'on'] ?? 'On'}</button>)}</p> : null}
        </Card>
        <WhoHasIt key={`who-${v.key}`} k={v.key} />
        <details className="easymore">
          <summary>More choices: places, phones, app versions, people and history</summary>
          <div className="grid">
          <Card title="Note">
            <label className="small">You may write a note for the history. It isn't needed.
              <input aria-label="Note" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
            {msg ? <p className="muted" role="status">{msg}</p> : null}
          </Card>
          <Card title="Limit it: phones and app versions">
            <div className="grid" style={{ gap: 6 }}>{MODES.map(m => <label key={m}><input type="radio" name="mode" checked={mode === m} disabled={v.protected && m !== 'on'} onChange={() => setMode(m)} /> {MODE_WORDS[m]}</label>)}</div>
            {v.clientLimitAllowed ? <div className="row mt">
              <span className="small">Only on:</span>{PLATFORMS.map(p => <label key={p}><input type="checkbox" checked={pl.includes(p)} onChange={e => setPl(e.target.checked ? [...pl, p] : pl.filter(x => x !== p))} /> {p === 'ios' ? 'iPhone' : p === 'android' ? 'Android' : 'Website'}</label>)}
              <input aria-label="Oldest app version that gets it" placeholder="Oldest app version, e.g. 1.4.0" value={minV} onChange={e => setMinV(e.target.value)} style={{ width: 210 }} />
            </div> : <p className="muted small">This switch guards money, privacy or safety, so it cannot be limited to some phones or versions: use off or a stop.</p>}
            <button className="btn sm prism" disabled={busy} onClick={() => run(() => api(`/admin/features/modes/${encodeURIComponent(v.key)}`, { method: 'PUT', body: body({ mode, ...(pl.length ? { platforms: pl } : {}), ...(minV ? { minAppVersion: minV } : {}) }) }), 'Saved successfully.')}>Save</button>
          </Card>
          <Card title="Stop it for a safety, legal or parent reason">
            {v.hold ? <><p className="muted">Stopped ({codeWord(v.hold.kind)}): {v.hold.reason}</p>
              <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/features/holds/${encodeURIComponent(v.key)}`, { method: 'DELETE', body: body({}) }), 'Released')}>Release</button></>
              : <div className="row">{HOLDS.map(h => <button key={h} className="btn sm ghost" disabled={busy || v.protected} onClick={() => run(() => api(`/admin/features/holds/${encodeURIComponent(v.key)}`, { method: 'PUT', body: body({ kind: h }) }), `Stopped: ${h}`)}>Stop: {h}</button>)}</div>}
          </Card>
          <RolloutCard key={v.key} k={v.key} r={v.rollout} off={busy || v.protected} reason={said} run={run} />
          <LocationRulesCard key={`where-${v.key}`} k={v.key} off={busy || v.protected} reason={said} run={run} />
          <Card title="Only for some people">
            <p className="muted small">To turn this on for chosen accounts while it stays off for everyone else, give them an <b>allow</b> in <a className="link" href="#/accessdesk">Access &amp; Credits</a>. A stop, a legal rule, a block or their own off still wins.</p>
          </Card>
          <Card title="People's own switch">
            <p className="muted">{v.userToggle ? 'People may switch this off for themselves where the app offers it.' : 'People cannot switch this off for themselves.'}</p>
            <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/features/user-toggle/${encodeURIComponent(v.key)}`, { method: 'PUT', body: body({ allowed: !v.userToggle }) }), v.userToggle ? 'People may no longer switch it' : 'People may now switch it')}>
              {v.userToggle ? 'Stop letting people switch it' : 'Let people switch it'}</button>
          </Card>
          <Card title={`History · ${v.history.length}`}>
            {v.history.length === 0 ? <p className="muted">No changes yet.</p> : (
              <table className="tbl"><thead><tr><th>When (IST)</th><th>Who</th><th>What</th><th>Before</th><th>After</th><th>Why</th><th></th></tr></thead>
                <tbody>{v.history.map((h, i) => <tr key={`${h.at}-${i}`}>
                  <td>{when(h.at)}</td><td>{h.byHandle ?? h.by}</td><td>{h.kind === 'userToggle' ? "people's switch" : h.kind === 'hold' ? 'stop' : 'limit'}</td>
                  <td className="small">{short(h.before)}</td><td className="small">{short(h.after)}</td><td className="small">{h.reason}</td>
                  <td><button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/features/history/${encodeURIComponent(v.key)}/rollback`, { method: 'POST', body: body({ index: i, at: h.at }) }), 'Put back')}>Put back</button></td>
                </tr>)}</tbody></table>)}
          </Card>
          </div>
        </details>
      </> : null}
    </div>
  );
}
