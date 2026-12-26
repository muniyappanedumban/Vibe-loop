/* Social engines (owner, 26 Dec): the 36 engines of the owner's page in one place, by group. Each has its switch, who may use it, under 18s, how it runs, its own
   values, its share of the people and its history. Nothing is stored here and no address is new: the switch and the rule are the Feature Center's, the values are
   app settings, the share is a rollout (enginesDesk.ts says what each choice means). Everything starts off. */
import { useMemo, useState, type ReactNode } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi } from '../api';
import { sure } from '../Ask';
import { Dialog } from '../Dialog';
import { ENGINE_GROUPS } from '../engineList';
import { ENGINES, KEYS, OWNER, RUNS, SEEN, WHO, asText, engineLog, finds, fromText, lineFor, own, ownerOnly, ruleFor, ruleTeens, runNow, teens, whoPick, whyNot, withKept, withMany, withRun, withoutOwn, type Engine, type Kept, type Layers, type Run, type Seen, type State, type WhoPick } from '../enginesDesk';
import { whoLine, type Row, type Rule } from '../newParts';
import { noted } from '../noted';
import { canUndo, getAt, withValue, type LayerHist } from '../settingHistory';
import { show } from '../settingsDiff';
import { tagLike } from '../settingsTag';
import { Off, SwitchRow, type Look } from '../TurnOn';
import { WhoForm } from './NewParts';
import { RolloutCard, type Rollout } from './RolloutCard';
import { SettingHistory, putBack } from './SettingsCompare';
import { SettingRow, checkValue, type Setting } from './UserAppSettings';
import { WhoHasIt } from './WhoHasIt';

type Layer = Record<string, unknown>; type Reg = { key: string; rollout?: Rollout | null; hold?: unknown };
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const Fold = ({ title, children }: { title: string; children: () => ReactNode }) => { const [open, setOpen] = useState(false); return <details className="mt" onToggle={e => setOpen((e.target as HTMLDetailsElement).open)}><summary>{title}</summary>{open ? children() : null}</details>; };      // loads only when it is opened

export function EnginesDesk() {
  const { Card, Search, Toggle, Pill } = KIT;
  const center = useApi<{ items: Row[] }>('/admin/features/center'), looks = useApi<{ items: Look[] }>(`/admin/turn-on?keys=${KEYS.join(',')}`), layers = useApi<{ layers: Layers }>('/admin/config/layers'), schema = useApi<{ settings: Setting[] }>('/admin/user-app/schema'), reg = useApi<Reg[]>('/admin/features/registry');
  const [q, setQ] = useState(''), [group, setGroup] = useState(''), [as, setAs] = useState<Seen>('member'), [open, setOpen] = useState<string | null>(null), [text, setText] = useState(false), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  const all = [center, looks, layers, schema, reg], bad = all.find(r => r.error);
  const by = useMemo(() => ({ row: new Map((center.data?.items ?? []).map(r => [r.id, r])), look: new Map((looks.data?.items ?? []).map(l => [l.key, l])), reg: new Map((reg.data ?? []).map(r => [r.key, r])), set: new Map((schema.data?.settings ?? []).map(s => [s.path, s])) }), [center.data, looks.data, reg.data, schema.data]);
  if (bad) return <Card title="Social engines"><Off r={bad} /></Card>;
  if (all.some(r => !r.data)) return <Card title="Social engines"><p className="muted" role="status">Loading…</p></Card>;
  const L = layers.data!.layers, base: Layer = L.base ?? {}; const reload = () => all.slice(0, 3).concat(reg).forEach(r => r.reload());
  const nameOf = (k: string) => by.look.get(k)?.name ?? by.row.get(k)?.name ?? k, rule = (k: string): Rule => by.row.get(k)?.rule ?? {};
  const state = (e: Engine): State => { const l = by.look.get(e.k), on = l?.on === true, r = by.reg.get(e.k)?.rollout; return { on, onlyOwner: ownerOnly(L, e.k, on), rule: rule(e.k), waits: (l?.also ?? []).filter(x => x.key !== e.k).map(x => x.name), pct: r && (r.state === 'published' || r.state === 'paused') ? r.pct : null, hold: !!by.reg.get(e.k)?.hold }; };
  /** One save: what it says when it worked, waits for a second person, or was refused. */
  const run = async (f: () => Promise<unknown>, done = 'Saved successfully.') => { setBusy(true); setMsg(''); try { await f(); setMsg(done); } catch (e) { setMsg(e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals.' : `Not saved. ${(e as Error).message}`); } finally { reload(); setBusy(false); } };
  const put = (layer: string, next: (l: Layer) => Layer) => { const cur = L[layer] ?? {}; return api(`/admin/config/${encodeURIComponent(layer)}`, { method: 'PUT', body: tagLike(next(cur), cur) }); };
  const putRule = async (k: string, next: Rule, what: string) => same(next, rule(k)) ? null : api(`/admin/features/center/${k}`, { method: 'PUT', body: { rule: next, was: rule(k), reason: await noted(`Who may use ${nameOf(k)}: ${what}`) } });
  const setWho = async (e: Engine, pick: WhoPick) => {
    const s = state(e), next = ruleFor(pick, s.rule ?? {}), line = lineFor(pick, next).toLowerCase();
    if (pick === 'owner') { if (s.on && !await sure(`Turn off ${nameOf(e.k)} for everybody except the owner account?`)) return; return run(async () => { await put(OWNER, l => withValue(l, ['features', e.k], true)); if (s.on) await put('base', l => withValue(l, ['features', e.k], false)); }); }
    if (s.onlyOwner && !await sure(`Turn on ${nameOf(e.k)} for: ${line}?`)) return;
    return run(async () => { await putRule(e.k, next, line); if (s.onlyOwner) await api(`/admin/turn-on/${e.k}`, { method: 'PUT' }); });
  };
  const many = async (es: Engine[], on: boolean, what: string) => {
    const stopped = on ? es.filter(e => by.look.get(e.k)?.stop) : [], go = es.filter(e => !stopped.includes(e) && (by.look.get(e.k)?.on === true) !== on); if (!go.length) { setMsg(`Nothing to change: ${on ? 'they are on already' : 'they are off already'}.`); return; }
    if (!await sure(on ? `Turn on ${go.length} of ${what} for everyone they are meant for? What they need comes on with them.` : `Turn off ${go.length} of ${what} for everyone? Nothing people made is deleted.`)) return;
    await run(() => put('base', l => withMany(l, go.map(e => e.k), on, k => (by.look.get(k)?.also ?? []).map(x => x.key))), stopped.length ? `Saved. Still off: ${stopped.map(e => nameOf(e.k)).join(', ')}. Open them to see why.` : undefined);
  };
  const shown = ENGINES.filter(e => (!group || e.group === group) && finds(q, e, nameOf(e.k), by.look.get(e.k)?.purpose ?? '')); const onNow = ENGINES.filter(e => by.look.get(e.k)?.on).length;
  return <>
    <Card title={`Social engines · ${onNow} of ${ENGINES.length} on`} extra={<div className="row wrap"><button className="btn sm ghost" disabled={busy} onClick={() => void many(ENGINES, true, 'all engines')}>Turn all on</button><button className="btn sm danger" disabled={busy || !onNow} onClick={() => void many(ENGINES, false, 'all engines')}>Turn all off</button><button className="btn sm ghost" onClick={() => setText(true)}>Settings as text</button></div>}>
      <p className="muted">Things people make and play with in stories, camera, clips, chats and with friends. Each starts off. People can put one away for themselves, and nothing they made is deleted when you turn one off.</p>
      <div className="row wrap" style={{ gap: 12 }}><Search v={q} set={setQ} ph="Search engines" />
        <div className="tabs">{['', ...ENGINE_GROUPS.map(g => g[0])].map(g => <button key={g || 'all'} className={group === g ? 'on' : ''} aria-pressed={group === g} onClick={() => setGroup(g)}>{g || 'All'}</button>)}</div>
        <label className="small">See it as <select value={as} onChange={e => setAs(e.target.value as Seen)}>{SEEN.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label></div>
      {msg ? <p role="status">{msg}</p> : null}
      <p className="small muted">The 30 photo filters have their own list in the <a className="link" href="#/filtermanager">Filter Manager</a>, the 30 face lenses are ticked under “30 face lenses” here, and message effects are on the <a className="link" href="#/effects">Effects</a> page.</p></Card>
    {ENGINE_GROUPS.map(([g]) => { const es = shown.filter(e => e.group === g), whole = ENGINES.filter(e => e.group === g), on = whole.filter(e => by.look.get(e.k)?.on).length; if (!es.length) return null;
      return <Card key={g} title={`${g} · ${on} of ${whole.length} on`} extra={<Toggle label={`All of ${g}`} on={on === whole.length} disabled={busy} onClick={() => void many(whole, on !== whole.length, g)} />}>
        {es.map(e => { const l = by.look.get(e.k); const s = state(e), no = whyNot(e, s, as), pick = whoPick(s.rule, s.onlyOwner), run1 = runNow(base, e.k); if (!l) return null;
          return <div key={e.k} data-engine={e.k}><SwitchRow d={l} reload={reload} />
            <div className="row wrap small" style={{ gap: 8 }}><Pill tone={no ? 'gray' : 'mint'}>{no || 'Has it'}</Pill><span className="muted">{lineFor(pick, s.rule)}{!e.adults && !teens(e, s.rule) ? ', 18 and over' : ''}{e.adults ? ', adults only' : ''}{run1 !== 'full' ? `, ${RUNS.find(r => r[0] === run1)![1].toLowerCase()}` : ''}</span>
              <button className="btn sm ghost" aria-expanded={open === e.k} aria-label={`${open === e.k ? 'Close' : 'Control'} ${nameOf(e.k)}`} onClick={() => setOpen(open === e.k ? null : e.k)}>{open === e.k ? 'Close' : 'Control'}</button></div>
            {open === e.k ? <Panel key={JSON.stringify([e.own.map(x => getAt(base, own(x)))])} e={e} s={s} name={nameOf(e.k)} row={by.row.get(e.k)} base={base} rows={e.own.map(x => by.set.get(own(x))).filter((x): x is Setting => !!x)} roll={by.reg.get(e.k)?.rollout ?? null} busy={busy} setWho={p => void setWho(e, p)} run={run}
              setTeens={yes => void run(() => putRule(e.k, ruleTeens(rule(e.k), yes), yes ? 'under 18s allowed' : '18 and over'))} setRun={r => void run(() => put('base', x => withRun(x, e.k, r)))} saveRule={r => void run(() => putRule(e.k, r, whoLine(r).toLowerCase()))} saveOwn={f => void run(() => put('base', f))} /> : null}</div>; })}</Card>; })}
    {!shown.length ? <Card title="Nothing found"><p className="muted">No engine matches “{q}”.</p></Card> : null}
    <Card title="Latest changes"><Fold title="Show who changed what">{() => <Log base={base} name={nameOf} label={p => by.set.get(p)?.label} busy={busy} run={run} />}</Fold></Card>
    {text ? <AsText start={asText(base, Object.fromEntries(KEYS.map(k => [k, rule(k)])))} ok={(p, v) => { const s = by.set.get(p); return !!s && checkValue(s, v) === null; }} close={() => setText(false)} load={async (kept, left) => {
      const ks = Object.keys(kept), on = ks.filter(k => kept[k].on).length; if (!await sure(`Load the settings of ${ks.length} engines? ${on} of them will be on, ${ks.length - on} off.`)) return; setText(false);
      await run(async () => { await put('base', l => withKept(l, kept)); for (const k of ks) await putRule(k, kept[k].rule ?? {}, 'loaded from text'); }, left ? `Saved. ${left} ${left === 1 ? 'line was' : 'lines were'} left out: not known here, or not allowed.` : undefined); }} /> : null}
  </>;
}

type RunIt = (f: () => Promise<unknown>, done?: string) => Promise<void>;
function Panel({ e, s, name, row, base, rows, roll, busy, setWho, setTeens, setRun, saveRule, saveOwn, run }: { e: Engine; s: State; name: string; row?: Row; base: Layer; rows: Setting[]; roll: Rollout | null; busy: boolean; setWho: (p: WhoPick) => void; setTeens: (yes: boolean) => void; setRun: (r: Run) => void; saveRule: (r: Rule) => void; saveOwn: (f: (l: Layer) => Layer) => void; run: RunIt }) {
  const [more, setMore] = useState(false); const [draft, setDraft] = useState<Layer>(base); const mine = rows.filter(r => !same(getAt(draft, r.path), getAt(base, r.path))); const wrong = mine.filter(r => getAt(draft, r.path) !== undefined && checkValue(r, getAt(draft, r.path)));
  const eff = rows.reduce((o, r) => getAt(o, r.path) === undefined ? withValue(o, r.path, r.default) : o, draft); const pick = whoPick(s.rule, s.onlyOwner), run1 = runNow(base, e.k); const changed = rows.some(r => getAt(base, r.path) !== undefined) || run1 !== 'full';
  return <div className="mt" style={{ padding: 12, borderRadius: 12, background: 'var(--surface2, #f4f2fb)' }}>
    <div className="row wrap" style={{ gap: 16 }}>
      <label className="small">Who can use it <select value={pick} disabled={busy} onChange={x => setWho(x.target.value as WhoPick)}>{WHO.map(([k, l]) => <option key={k} value={k}>{l}</option>)}{pick === 'hand' ? <option value="hand">{lineFor(pick, s.rule)}</option> : null}</select></label>
      {e.adults ? <span className="small">Under 18s: not allowed. The server keeps it that way.</span> : <label className="small">Under 18s <select value={teens(e, s.rule) ? 'yes' : 'no'} disabled={busy} onChange={x => setTeens(x.target.value === 'yes')}><option value="yes">Allowed</option><option value="no">Not allowed</option></select></label>}
      {e.calm ? <span className="small muted">Nothing in it moves by itself, so there is nothing to slow down.</span> : <label className="small">Running <select value={run1} disabled={busy} onChange={x => setRun(x.target.value as Run)}>{RUNS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>}
      {row ? <button className="btn sm ghost" aria-expanded={more} onClick={() => setMore(!more)}>{more ? 'Fewer choices' : 'More choices: place, plan, phone'}</button> : null}</div>
    {more && row ? <WhoForm row={row} busy={busy} close={() => setMore(false)} save={r => { setMore(false); saveRule(r); }} /> : null}
    {rows.map(r => <SettingRow key={r.path} s={r} eff={eff} draft={draft} disabled={busy} upd={f => setDraft(d => { const n = JSON.parse(JSON.stringify(d)) as Layer; f(n); return n; })} />)}
    <div className="row wrap mt" style={{ gap: 8 }}>{rows.length ? <button className="btn sm prism" disabled={busy || !mine.length || !!wrong.length} onClick={() => saveOwn(l => mine.reduce((o, r) => withValue(o, r.path, getAt(draft, r.path)), l))}>Save</button> : null}
      {mine.length ? <button className="btn sm ghost" disabled={busy} onClick={() => setDraft(base)}>Discard</button> : null}
      <button className="btn sm ghost" disabled={busy || !changed} onClick={async () => { if (await sure(`Put the values of ${name} back to normal, at full speed? Its switch and who may use it stay.`)) saveOwn(l => withoutOwn(l, e)); }}>Put this engine back to normal</button></div>
    <Fold title={`Part of the people first${typeof s.pct === 'number' ? `: ${s.pct} %` : ''}`}>{() => <Share k={e.k} roll={roll} busy={busy} run={run} />}</Fold>
    <Fold title="Who has it now">{() => <WhoHasIt k={e.k} />}</Fold>
    <Fold title="History of its switch">{() => <SettingHistory layer="base" path={`features.${e.k}`} />}</Fold></div>;
}

function Share({ k, roll, busy, run }: { k: string; roll: Rollout | null; busy: boolean; run: RunIt }) {
  const [why, setWhy] = useState('');
  return <><label className="small">Why (5 characters or more) <input value={why} maxLength={300} onChange={e => setWhy(e.target.value)} /></label>
    <RolloutCard k={k} r={roll} off={busy || why.trim().length < 5} reason={why.trim()} run={(f, done) => run(f, `${done}.`)} /></>;
}

function Log({ base, name, label, busy, run }: { base: Layer; name: (k: string) => string; label: (path: string) => string | undefined; busy: boolean; run: RunIt }) {
  const h = useApi<LayerHist[]>('/admin/config/base/history'); const [most, setMost] = useState(20); if (!h.data) return <p className="muted" role={h.error ? 'alert' : 'status'}>{h.error ?? 'Loading…'}</p>;
  const rows = engineLog(h.data); if (!rows.length) return <p className="muted">No engine was changed in the last 50 saves.</p>;
  return <><table className="tbl"><thead><tr><th>When (IST)</th><th>Who</th><th>What</th><th>Was</th><th>Became</th><th /></tr></thead><tbody>{rows.slice(0, most).map(c => { const what = label(c.path) ?? `${name(c.k)}: switch`; return <tr key={`${c.version} ${c.path}`}><td>{when(c.at)}</td><td>{c.by}</td><td>{what}</td><td>{show(c.was)}</td><td>{show(c.now)}</td>
    <td>{canUndo(c) ? <button className="btn sm ghost" disabled={busy} aria-label={`Undo: ${what}`} onClick={async () => { if (await sure(`Put “${what}” back to ${show(c.was)}? Only this changes.`)) { await run(() => putBack('base', c.path, c, base)); h.reload(); } }}>Undo</button> : null}</td></tr>; })}</tbody></table>
    {rows.length > most ? <button className="btn sm ghost mt" onClick={() => setMost(most + 20)}>Show more</button> : null}<p className="small muted">Changes to who may use an engine are in the <a className="link" href="#/switchdesk">Switch desk</a>.</p></>;
}

function AsText({ start, ok, load, close }: { start: string; ok: (path: string, v: unknown) => boolean; load: (kept: Kept, left: number) => Promise<void>; close: () => void }) {
  const [v, setV] = useState(start); const [say, setSay] = useState('');
  return <Dialog backClassName="drawer-wrap" className="drawer" label="Settings as text" onClose={close}><header className="drawer-h"><b>Settings as text</b></header>
    <p className="small muted">Copy this to keep it, or paste such a text and load it. Only what fits the engines is taken.</p><textarea aria-label="Settings as text" rows={18} style={{ width: '100%' }} spellCheck={false} value={v} onChange={e => setV(e.target.value)} />{say ? <p role="status" className="small">{say}</p> : null}
    <div className="row wrap" style={{ gap: 8 }}><button className="btn sm ghost" onClick={() => { navigator.clipboard?.writeText(v).then(() => setSay('Copied.'), () => setSay('Select the text and copy it by hand.')); }}>Copy</button>
      <button className="btn sm" disabled={v === start} onClick={() => { const r = fromText(v, ok); if (!r) { setSay('This is not a settings text of the social engines.'); return; } void load(r.kept, r.left); }}>Load</button><button className="btn sm ghost" onClick={close}>Close</button></div></Dialog>;
}
