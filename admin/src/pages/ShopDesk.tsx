// The Shop page (owner, 16 Dec; switch shop, OFF): every desk in one place. A desk is registered on the server (backend/app/shop_admin.py) and drawn here; this page adds
// Places, Switches, Must-have and Staff. While the shop is off only what prepares the opening is shown.
import { RajiHelpers } from './RajiHelpers';
import { careful, noted } from '../noted';
import { useEffect, useRef, useState } from 'react';
import { KIT, Who } from '../App';
import { api, API_URL, ApprovalPending, downloadCsv, postDownload, uploadFile, useApi } from '../api';
import { ask as askWhy } from '../Ask';
import { reasonOk } from '../simplePlaces';
import { WhoForm } from './NewParts';
import { everyId } from '../bulkPick';
import { deskOf } from '../exact';
import LiftAsk from './LiftAsk';
import { OrderTry } from './OrderTry';
import { ShopReports } from './ShopReports';
import { LiftAreas, LiftRides } from './ListDesks';
import { Off, Quiet  } from '../TurnOn';
import { named, PaperHistory } from '../PaperHistory';
import { whoLine, type Row } from '../newParts';
import { codeWord } from '../plainWords';
import { barAt, cellText, changes, filledIn, opensAtOnce, indiaDay, isVideo, marks, nextRule, NOT_SET, rowTime, ruleWord, tabPairs, tabsOf, typedOf, type Cell, type Desk, type Field, type DeskPage, type Home, type Part } from '../shopDesk';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { SavedFilterBar } from './SavedFilterBar';
import { Many, Pick, PickAll, useChosen } from './BulkBar';
import { DeskBulk } from './DeskBulk';

type State = { code: string; name: string }; type District = { id: string; name: string };
/** One change: ask why, send, say what happened. */
function useSave() {
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const save = async (what: string, run: (reason: string) => Promise<{ said?: string } | unknown>, after?: () => void, plain = false) => {
    const reason = await (plain ? noted : askWhy)(`${what}\nWhy? (5 characters or more; kept in the history)`);
    if (reason === null) { setMsg('Cancelled: nothing was changed.'); return; }
    if (!reasonOk(reason)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true); try { const r = await run(reason.trim()) as { said?: string } | undefined; setMsg(r?.said ?? 'Saved successfully.'); after?.(); }
    catch (e) { setMsg(e instanceof ApprovalPending ? 'Waiting for a second person to approve it.' : `Not saved: ${(e as Error).message}`); } finally { setBusy(false); }
  };
  return { busy, msg, setMsg, save };
}
const Said = ({ msg }: { msg: string | null }) => msg ? <p role="status" className="small">{msg}</p> : null;
const Show = ({ c }: { c: Cell | undefined }) => c && typeof c === 'object' && 'person' in c ? <Who id={c.person}>{c.name}</Who> : typeof c === 'boolean' ? <KIT.Pill tone={c ? 'mint' : 'gray'}>{c ? 'On' : 'Off'}</KIT.Pill> : c && typeof c === 'object' && 'unset' in c ? <span className="muted">{NOT_SET}</span> : <>{cellText(c)}</>;
const Switch = ({ on, label, busy, go }: { on: boolean; label: string; busy: boolean; go: () => void }) => <button className={on ? 'btn sm' : 'btn sm ghost'} role="switch" aria-checked={on} aria-label={label} disabled={busy} onClick={go}>{on ? 'On' : 'Off'}</button>;

function Paper({ id, v, off, put, pdf }: { id: string; pdf?: boolean; v: string | boolean; off: boolean; put: (x: string) => void }) {
  const [say, setSay] = useState('');
  const pick = async (file?: File) => { if (!file) return; setSay('Sending…'); try { put((await uploadFile(file)).url); setSay('Added. Save to keep it.'); } catch (e) { setSay((e as Error).message); } };
  return <><input id={id} type="file" accept={pdf ? 'image/jpeg,image/png,application/pdf' : 'image/*'} disabled={off} onChange={e => void pick(e.target.files?.[0])} /><br /><span className="muted small" role="status">{say || (v ? 'There is one. Choose another to replace it.' : '')}</span></>;
}
function Line({ f, v, off, put }: { f: Field; v: string | boolean; off: boolean; put: (x: string | boolean) => void }) {
  const id = `sr-${f.key}`;
  return <tr><td><label htmlFor={id}><b>{f.name}</b></label>{f.note ? <><br /><span className="muted small">{f.note}</span></> : null}</td><td>
    {f.kind === 'paper' ? <Paper id={id} v={v} off={off} put={put} pdf={f.key === 'file'} /> : f.kind === 'long' ? <textarea id={id} rows={10} maxLength={40000} style={{ width: 'min(640px, 100%)' }} placeholder={NOT_SET} value={String(v)} disabled={off} onChange={e => put(e.target.value)} /> : f.kind === 'date' || f.kind === 'time' ? <input id={id} type={f.kind} value={String(v)} disabled={off} onChange={e => put(e.target.value)} />
      : f.kind === 'switch' ? <input id={id} type="checkbox" checked={v === true} disabled={off} onChange={e => put(e.target.checked)} />
      : f.kind === 'choice' ? <select id={id} value={String(v)} disabled={off} onChange={e => put(e.target.value)}><option value="">{NOT_SET}</option>{(f.choices ?? []).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        : <span style={{ whiteSpace: 'nowrap' }}>{f.kind === 'paise' ? '₹ ' : ''}<input id={id} inputMode={f.kind === 'text' ? undefined : 'decimal'} maxLength={f.kind === 'text' ? 500 : 14} style={f.kind === 'text' ? { width: 'min(420px, 60vw)' } : { width: 110 }} placeholder={NOT_SET} value={String(v)} disabled={off} onChange={e => put(e.target.value)} /></span>}</td></tr>;
}

const PAPERS = ['papers', 'sellers', 'drivers', 'lift-vehicles'];      // desks that decide about papers: the name is asked once, the decisions are shown below
type One = { title: string; link?: { page: string; name: string }; tags?: string[]; pictures?: string[]; files?: { name: string; path: string }[]; table?: { head: string[]; rows: Cell[][] }; facts?: [string, string, Cell][]; actions?: { key: string; name: string; danger?: boolean; seen?: string; fields?: (Field & { must?: boolean })[] }[] };
function OneCard({ desk, id, close, changed }: { desk: string; id: string; close: () => void; changed: () => void }) {
  const { Card, Gate } = KIT; const path = `/admin/shop/desks/${desk}/${encodeURIComponent(id)}`; const r = useApi<One>(path); const s = useSave(); const [ask, setAsk] = useState<string | null>(null); const [typed, setTyped] = useState<Record<string, string | boolean>>({});
  const only = opensAtOnce(id, r.data?.actions); const now = r.data?.actions?.find(a => a.key === (ask ?? only)); const filled = filledIn(now?.fields ?? [], typed);
  const go = (a: { key: string; name: string; seen?: string }, values: object) => s.save(`${a.name}: ${r.data!.title}.`, async reason => { if (PAPERS.includes(desk) && !await named()) throw new Error('write your name first'); return api(path, { method: 'POST', body: { action: a.key, reason, values: a.seen ? { ...values, seen: a.seen } : values } }); }, () => { setAsk(null); setTyped({}); r.reload(); changed(); });
  const top = useRef<HTMLDivElement>(null); useEffect(() => { if (r.data) top.current?.scrollIntoView({ block: 'nearest' }); }, [!r.data]);
  return <Gate rs={[r]}>{() => { const d = r.data!; return <div ref={top} style={{ scrollMarginTop: 90 }}><Card title={d.title} extra={<button className="btn sm ghost" onClick={close}>Close</button>}>
    <Said msg={s.msg} />
    {d.tags?.length ? <div className="chips mb">{d.tags.map(t => <KIT.Pill key={t} tone="gray">{t}</KIT.Pill>)}</div> : null}
    {d.link ? <p><a className="btn sm ghost" href={`#/${d.link.page}`}>Open {d.link.name}</a></p> : null}
    {d.pictures?.length ? <div className="row mb" style={{ flexWrap: 'wrap' }}>{d.pictures.map((p, i) => { const u = p.startsWith('/') ? API_URL + p : p; return isVideo(p) ? <video src={u} controls preload="metadata" style={{ height: 160, borderRadius: 10 }} key={p} /> : <a key={p} href={u} target="_blank" rel="noreferrer"><img src={u} alt={`${d.title}, picture ${i + 1}`} style={{ height: 110, maxWidth: 200, objectFit: 'cover', borderRadius: 10 }} /></a>; })}</div> : null}
    {d.files?.length ? <div className="row mb" style={{ flexWrap: 'wrap' }}>{d.files.map(f => <button key={f.path} className="btn sm ghost" disabled={s.busy} onClick={() => s.save(`Open ${f.name}.`, reason => postDownload(f.path, { reason }, f.name), () => undefined)}>Open {f.name}</button>)}</div> : null}
    {d.table ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr>{d.table.head.map(h => <th key={h}>{h}</th>)}</tr></thead><tbody>{d.table.rows.map((x, i) => <tr key={i}>{x.map((c, j) => <td key={j}><Show c={c} /></td>)}</tr>)}</tbody></table></div> : null}
    {d.facts?.length ? <table className="tbl"><tbody>{d.facts.map(([n, note, v]) => <tr key={n}><td><b>{n}</b>{note ? <><br /><span className="muted small">{note}</span></> : null}</td><td style={{ whiteSpace: 'pre-wrap' }}><Show c={v} /></td></tr>)}</tbody></table> : null}
    {d.actions?.length && !only ? <div className="row mt" style={{ flexWrap: 'wrap' }}>{d.actions.map(a => <button key={a.key} className={a.danger ? 'btn danger' : 'btn'} aria-expanded={a.fields?.length ? ask === a.key : undefined} disabled={s.busy} onClick={() => a.fields?.length ? (setTyped({}), setAsk(ask === a.key ? null : a.key)) : go(a, {})}>{a.name}</button>)}</div> : null}
    {now?.fields ? <div className="mt"><table className="tbl"><tbody>{now.fields.map(f => <Line key={f.key} f={f} v={typed[f.key] ?? typedOf({ ...f, value: f.value ?? null })} off={s.busy} put={x => setTyped({ ...typed, [f.key]: x })} />)}</tbody></table>
      {filled.problem && Object.keys(typed).length ? <p className="small" style={{ color: 'var(--danger)' }}>{filled.problem}</p> : null}<button className={now.danger ? 'btn danger' : 'btn'} disabled={s.busy || !!filled.problem} onClick={() => go(now, filled.values)}>{now.name}</button></div> : null}
  </Card>{PAPERS.includes(desk) ? <PaperHistory of={id} /> : null}</div>; }}</Gate>;
}

function Rules({ page, path, reload }: { page: DeskPage; path: string; reload: () => void }) {
  const [typed, setTyped] = useState<Record<string, string | boolean>>({}); const s = useSave(); const fields = page.settings!; const c = changes(fields, typed);
  return <KIT.Card title="Rules"><Said msg={s.msg} />
    <table className="tbl"><tbody>{fields.map(f => <Line key={f.key} f={f} v={typed[f.key] ?? typedOf(f)} off={!page.canChange || !!f.locked || s.busy} put={x => setTyped({ ...typed, [f.key]: x })} />)}</tbody></table>
    {c.problem ? <p className="small" style={{ color: 'var(--danger)' }}>{c.problem}</p> : null}
    {page.canChange ? <div className="row mt"><button className="btn" disabled={s.busy || !c.names.length || !!c.problem} onClick={() => s.save(`Change ${c.names.join(', ')}.`, reason => api(path, { method: 'PUT', body: { values: c.values, reason } }), () => { setTyped({}); reload(); }, !careful(`${path} ${c.names.join(' ')}`))}>Save</button><button className="btn ghost" disabled={s.busy || !Object.keys(typed).length} onClick={() => setTyped({})}>Undo changes</button></div> : null}
  </KIT.Card>;
}

/** Who has which place, and when. On a phone the days scroll sideways. */
function Calendar({ d, tab, setTab, open }: { d: DeskPage; tab: string; setTab: (t: string) => void; open: (id: string) => void }) {
  const [day, span] = [tab.split(':')[0] || (d.from ? indiaDay(d.from) : ''), tab.split(':')[1] || 'week']; const from = d.from ?? 0, until = d.until ?? 1; const go = (n: number) => setTab(`${indiaDay(n > 0 ? until : from - Math.min(until - from, 366 * 86_400_000))}:${span}`);
  return <><div className="row mb" style={{ flexWrap: 'wrap' }}><button className="btn sm ghost" onClick={() => go(-1)}>Earlier</button><input type="date" aria-label="From" value={day} onChange={e => e.target.value && setTab(`${e.target.value}:${span}`)} /><button className="btn sm ghost" onClick={() => go(1)}>Later</button>
    <div className="tabs">{[['day', 'Day'], ['week', 'Week'], ['month', 'Month'], ['year', 'Year']].map(([k, l]) => <button key={k} className={span === k ? 'on' : ''} aria-pressed={span === k} onClick={() => setTab(`${day}:${k}`)}>{l}</button>)}</div></div>
    {d.calendar!.length ? <div style={{ overflowX: 'auto' }} className="mb"><div style={{ minWidth: 640 }}>
      <div style={{ position: 'relative', height: 22, marginLeft: 190 }}>{marks(from, until).map(m => <span key={m.left} className="muted small" style={{ position: 'absolute', left: `${m.left}%` }}>{m.word}</span>)}</div>
      {d.calendar!.map((l, i) => <div key={i} style={{ display: 'flex', alignItems: 'center', borderTop: '1px solid var(--line)' }}><div className="small" style={{ width: 190, flex: 'none', paddingRight: 8 }}><b>{l.place}</b><br /><span className="muted">{l.area}{l.lane > 1 ? `, ${l.lane}` : ''}</span></div>
        <div style={{ position: 'relative', flex: 1, height: 44 }}>{l.bars.map(b => { const at = barAt(b, from, until); return <button key={b.id + b.from} className={b.waits ? 'btn sm ghost' : 'btn sm'} title={`${b.name}${b.waits ? ', waiting' : ''}`} onClick={() => open(b.id)} style={{ position: 'absolute', top: 6, left: `${at.left}%`, width: `${at.width}%`, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', display: 'block' }}>{b.name}{b.waits ? ', waiting' : ''}</button>; })}</div></div>)}</div></div>
      : <p className="muted">Nothing is booked in these days.</p>}</>;
}

function DeskView({ desk }: { desk: Desk }) {
  const fromLink = new URLSearchParams(location.hash.split('?')[1] ?? '').get('q') ?? '';      // a link may open the desk already filtered (#/shop?desk=fees&q=cater_)
  const { Card, Gate, Search } = KIT; const [q, setQ] = useState(fromLink); const [sent, setSent] = useState(fromLink); const [state, setState] = useState(''); const [tab, setTab] = useState(''); const [days, setDays] = useState(['', '']); const [bad, setBad] = useState(''); const [after, setAfter] = useState<string[]>([]); const [open, setOpen] = useState<string | null>(() => deskOf(location.hash)?.[0] === desk.key ? deskOf(location.hash)![1] : null);
  useEffect(() => { const t = setTimeout(() => { setSent(q.trim()); setAfter([]); }, 350); return () => clearTimeout(t); }, [q]);
  const states = useApi<State[]>('/geo/states'); const path = `/admin/shop/desks/${desk.key}`; const last = after[after.length - 1] ?? '';
  const r = useApi<DeskPage>(`${path}?q=${encodeURIComponent(sent)}&state=${state}&tab=${encodeURIComponent(tab)}&after=${encodeURIComponent(last)}`);
  const queue = `shop-${desk.key}`, first = useUrgentFirst(r.data?.work ? queue : ''); const pick = useChosen((r.data?.rows ?? []).filter(x => x.id !== 'new').map(x => x.id), r.data?.many === true, r.data?.next || after.length ? () => everyId(async a => { const x = await api<DeskPage>(`${path}?q=${encodeURIComponent(sent)}&state=${state}&tab=${encodeURIComponent(tab)}&limit=100&after=${encodeURIComponent(a)}`); return { ids: (x.rows ?? []).filter(y => y.id !== 'new').map(y => y.id), next: x.next }; }) : undefined, `${sent}|${state}|${tab}`);
  return <><Gate rs={[r]}>{() => { const d = r.data!; const ranged = !!d.tabs && tabPairs(d.tabs).some(([k]) => k === 'week');
    const dates = (a: string, b: string) => { setDays([a, b]); if (a && b && a <= b) { setTab(`${a}:${b}`); setAfter([]); } };
    return <>
    {d.note && !d.head?.length ? <p className="muted">{d.note}</p> : null}
    {d.head?.length ? <Card title={d.name}>
      <div className="row mb" style={{ flexWrap: 'wrap' }}><Search v={q} set={setQ} ph="Search" />{d.byPlace ? <select aria-label="State" value={state} onChange={e => { setState(e.target.value); setAfter([]); }}><option value="">All places</option>{(states.data ?? []).map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select> : null}
        {d.tabs?.length ? <div className="tabs">{tabPairs(d.tabs).map(([k, l]) => <button key={k} className={(tab || tabPairs(d.tabs!)[0][0]) === k ? 'on' : ''} aria-pressed={(tab || tabPairs(d.tabs!)[0][0]) === k} onClick={() => { setTab(k); setDays(['', '']); setAfter([]); }}>{l}</button>)}</div> : null}</div>
      {ranged ? <div className="row mb" style={{ flexWrap: 'wrap' }}><label className="small">From <input type="date" value={days[0]} onChange={e => dates(e.target.value, days[1])} /></label><label className="small">To <input type="date" value={days[1]} min={days[0]} onChange={e => dates(days[0], e.target.value)} /></label></div> : null}
      {d.note ? <p className="muted">{d.note}</p> : null}
      <SavedFilterBar table={queue} f={{ state: [state, setState], tab: [d.tabs?.length && tab === tabPairs(d.tabs)[0][0] ? '' : tab, v => { setTab(v); setDays(['', '']); }] }} then={() => setAfter([])} />
      {d.calendar ? <Calendar d={d} tab={tab} setTab={t => { setTab(t); setAfter([]); }} open={setOpen} /> : null}
      {d.rows?.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><PickAll p={pick} />{d.head.map(h => <th key={h}>{h}</th>)}</tr></thead><tbody>{first(d.rows, x => !!d.work && x.id).map(x => <tr key={x.id} className={open === x.id ? 'sel' : ''}><Pick p={pick} id={x.id} name={cellText(x.cells[0])} free={x.id === 'new'} />{x.cells.map((c, i) => <td key={i}>{i === 0 && d.opens ? <button className="btn sm ghost" onClick={() => setOpen(x.id)}><Show c={c} /></button> : <Show c={c} />}{i === 0 && d.work ? <WorkLine q={queue} id={x.id} at={rowTime(x.cells)} label={cellText(c)} /> : null}</td>)}</tr>)}</tbody></table></div>
        : <p className="muted">{sent || state ? 'Nothing found.' : 'Nothing here yet.'}</p>}
      <DeskBulk desk={desk.key} p={pick} done={r.reload} />
      {d.rows?.length ? <div className="row mt"><button className="btn sm ghost" onClick={() => { setBad(''); void downloadCsv(`/admin/shop/files/${desk.key}.csv?q=${encodeURIComponent(sent)}&state=${state}&tab=${encodeURIComponent(tab)}`, `shop-${desk.key}.csv`).catch(e => setBad((e as Error).message)); }}>Save as CSV</button>{bad ? <span className="small" role="status">{bad}</span> : null}</div> : null}
      {after.length || d.next ? <div className="row mt"><button className="btn sm ghost" disabled={!after.length} onClick={() => setAfter(after.slice(0, -1))}>Back</button><button className="btn sm ghost" disabled={!d.next} onClick={() => setAfter([...after, d.next!])}>Next</button></div> : null}
    </Card> : null}
    {d.settings?.length ? <Rules key={desk.key} page={d} path={path} reload={r.reload} /> : null}</>; }}</Gate>
    {open ? <OneCard key={open} desk={desk.key} id={open} close={() => setOpen(null)} changed={r.reload} /> : null}</>;
}

type Place = { key: string; name: string; own: Record<string, boolean>; now: Record<string, boolean> };
function Places() {
  const { Card, Gate, Search } = KIT; const [q, setQ] = useState(''); const [sent, setSent] = useState(''); const [svc, setSvc] = useState(''); const s = useSave();
  useEffect(() => { const t = setTimeout(() => setSent(q.trim()), 350); return () => clearTimeout(t); }, [q]);
  const r = useApi<{ services: { key: string; name: string; on: boolean }[]; places: Place[]; canChange: boolean }>(`/admin/shop/places?q=${encodeURIComponent(sent)}`);
  return <Card title="Services in each place"><p className="muted">The closest rule wins: the city, then its state, then all India. Press one to change it: open, closed, as around it.</p><Said msg={s.msg} />
    <div className="mb"><Search v={q} set={setQ} ph="State, district or city" /></div>
    <Gate rs={[r]}>{() => { const d = r.data!; const off = d.services.filter(x => !x.on); return <>
      {d.places.length ? <Many ids={d.places.map(p => p.key)} may={d.canChange} name={id => d.places.find(p => p.key === id)?.name ?? id} done={r.reload}
        acts={([[true, 'Open'], [false, 'Close'], [null, 'As around it']] as const).map(([v, n]) => { const x = d.services.find(y => y.key === svc) ?? d.services[0]; const own = (id: string) => d.places.find(p => p.key === id)?.own[x.key] ?? null; const put = (id: string, value: boolean | null, reason: string) => api(`/admin/shop/places/${encodeURIComponent(id)}`, { method: 'PUT', body: { values: { [x.key]: value }, reason } });
          return { key: String(v), name: `${n}: ${x.name}`, no: (id: string) => own(id) === v ? 'Already so' : null, each: (id: string, why: string) => put(id, v, why), undo: (id: string, why: string) => put(id, own(id), why) }; })}>{pk => <div style={{ overflowX: 'auto' }}>
        {pk.on ? <label className="small">For the chosen places: <select value={svc || d.services[0]?.key} onChange={e => setSvc(e.target.value)}>{d.services.map(x => <option key={x.key} value={x.key}>{x.name}</option>)}</select></label> : null}
        <table className="tbl"><thead><tr><PickAll p={pk} /><th>Place</th>{d.services.map(x => <th key={x.key}>{x.name}</th>)}</tr></thead><tbody>{d.places.map(p => <tr key={p.key}><Pick p={pk} id={p.key} name={p.name} /><td><b>{p.name}</b></td>{d.services.map(x => { const own = p.own[x.key]; const now = !!p.now[x.key]; const next = nextRule(own); const word = ruleWord(own, now);
        return <td key={x.key}><button className={now ? 'btn sm' : 'btn sm ghost'} aria-label={`${x.name} in ${p.name}: ${word}`} title={word} disabled={s.busy || !d.canChange} onClick={() => s.save(`${x.name} in ${p.name}: ${next === null ? 'as around it' : next ? 'open' : 'closed'}.`, reason => api(`/admin/shop/places/${encodeURIComponent(p.key)}`, { method: 'PUT', body: { values: { [x.key]: next }, reason } }), r.reload)}>{now ? 'Open' : 'Closed'}</button>{own === undefined ? null : <><br /><span className="muted small">own rule</span></>}</td>; })}</tr>)}</tbody></table></div>}</Many> : <p className="muted">No such place.</p>}
      {off.length ? <p className="note">Also switched off for everyone: {off.map(x => x.name).join(', ')}. See Switches.</p> : null}</>; }}</Gate></Card>;
}

function Switches() {
  const { Card, Gate, Search } = KIT; const p = useApi<{ parts: Part[] }>('/admin/shop/parts'); const c = useApi<{ items: Row[] }>('/admin/features/center'); const [q, setQ] = useState(''); const [open, setOpen] = useState<string | null>(null); const s = useSave();
  return <Card title="Switches"><p className="muted">Off: the button and the page are gone, and the server refuses it. Orders, bills and money back stay.</p><Said msg={s.msg} /><div className="mb"><Search v={q} set={setQ} ph="Find a part" /></div>
    <Gate rs={[p, c]}>{() => { const all = p.data!.parts; const main = all.find(x => x.key === 'shop')?.on; const rows = all.filter(x => `${x.name} ${x.line}`.toLowerCase().includes(q.trim().toLowerCase()));
      const reload = () => { p.reload(); c.reload(); }; const groups = [...new Set(rows.map(x => x.group))];
      return rows.length ? <table className="tbl"><tbody>{groups.map(g => [<tr key={g}><th colSpan={3} scope="colgroup" style={{ textAlign: 'left' }}>{g}</th></tr>, ...rows.filter(x => x.group === g).map(x => { const row = c.data!.items.find(i => i.id === x.key); const who = whoLine(row?.rule);
        return [<tr key={x.key}><td><b>{x.name}</b><br /><span className="muted small">{x.line}{x.on && !main ? ' Waiting for: Shop.' : ''}</span></td>
          <td>{row ? <button className="btn sm ghost" aria-expanded={open === x.key} aria-label={`Who may use ${x.name}: ${who}`} onClick={() => setOpen(open === x.key ? null : x.key)}>{who}</button> : null}</td>
          <td><Switch on={x.on} label={x.name} busy={s.busy} go={() => s.save(`Turn ${x.on ? 'off' : 'on'}: ${x.name}.`, reason => api(`/admin/features/center/${x.key}/switch`, { method: 'PUT', body: { on: !x.on, reason } }), reload, !careful(`${x.key} ${x.name}`))} /></td></tr>,
        open === x.key && row ? <tr key={x.key + '-who'}><td colSpan={3}><WhoForm row={row} busy={s.busy} close={() => setOpen(null)} save={(rule, was) => s.save(`Who may use ${x.name}: ${whoLine(rule)}.`, reason => api(`/admin/features/center/${x.key}`, { method: 'PUT', body: { rule, was, reason } }), reload)} /></td></tr> : null]; })])}</tbody></table> : <p className="muted">Nothing found.</p>; }}</Gate>
    <p className="note"><a href="#/accessdesk">One person</a></p></Card>;
}

function Must() {
  const r = useApi<{ must: { name: string; who: string }[] }>('/admin/shop/parts');
  return <KIT.Card title="Must-have"><p className="muted">These stay while the shop is on. They have no switch.</p><KIT.Gate rs={[r]}>{() => <table className="tbl"><tbody>{[...new Set(r.data!.must.map(m => m.who))].map(w => [<tr key={w}><th colSpan={2} scope="colgroup" style={{ textAlign: 'left' }}>{w}</th></tr>, ...r.data!.must.filter(m => m.who === w).map(m => <tr key={m.name}><td>{m.name}</td><td><KIT.Pill tone="mint">Always on</KIT.Pill></td></tr>)])}</tbody></table>}</KIT.Gate></KIT.Card>;
}

const RIGHTS: [string, string][] = [['shop_stores', 'Stores'], ['shop_drivers', 'Delivery people'], ['shop_money', 'Money'], ['shop_help', 'Help'], ['config', 'Switches']];
type Person = { id: string; handle: string; name: string; role: string | null; kind: string; places: string[] } & Record<string, unknown>; type Hit = { id: string; handle: string; name: string; role: string };
function Staff() {
  const { Card, Gate, Search } = KIT; const r = useApi<{ roles: { key: string; name: string }[]; people: Person[]; canGive: boolean }>('/admin/shop/staff'); const states = useApi<State[]>('/geo/states'); const s = useSave();
  const [q, setQ] = useState(''); const [find, setFind] = useState(''); const [hits, setHits] = useState<Hit[] | null>(null); const [who, setWho] = useState<Hit | null>(null); const [role, setRole] = useState('shop_manager'); const [state, setState] = useState(''); const [cities, setCities] = useState<string[]>([]);
  const near = useApi<District[]>(state ? `/geo/states/${state}/districts` : null);
  const look = async () => { try { const x = await api<{ items?: Hit[] } | Hit[]>(`/admin/users?q=${encodeURIComponent(find.trim())}&limit=20`); setHits(Array.isArray(x) ? x : x.items ?? []); } catch (e) { s.setMsg((e as Error).message); } };
  return <Card title="Who may do what"><Said msg={s.msg} /><Gate rs={[r]}>{() => { const d = r.data!; const rows = d.people.filter(p => `${p.name} ${p.handle}`.toLowerCase().includes(q.trim().toLowerCase())); const place = states.data?.find(x => x.code === state)?.name; const roleName = d.roles.find(x => x.key === role)?.name ?? '';
    return <><div className="mb"><Search v={q} set={setQ} ph="Find a person" /></div>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Person</th><th>Role</th><th>Places</th>{RIGHTS.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead><tbody>{rows.map(p => <tr key={p.id}><td><b>{p.name}</b><br /><span className="muted small">{p.handle}</span></td><td>{p.role ?? p.kind.replace(/_/g, ' ')}</td><td>{p.places.length ? p.places.join(', ') : 'All India'}</td>{RIGHTS.map(([k]) => <td key={k}>{p[k] ? 'Yes' : '–'}</td>)}</tr>)}</tbody></table></div>
      {d.canGive ? <div className="mt"><b>Give a role</b>
        <div className="row mt" style={{ flexWrap: 'wrap' }}><input aria-label="Person" placeholder="Name, handle or e-mail" value={find} onChange={e => setFind(e.target.value)} /><button className="btn sm" disabled={!find.trim()} onClick={look}>Search</button></div>
        {hits ? hits.length ? <div className="chips mt">{hits.map(h => <button key={h.id} className={who?.id === h.id ? 'btn sm' : 'btn sm ghost'} aria-pressed={who?.id === h.id} onClick={() => setWho(h)}>{h.name} · {h.handle}</button>)}</div> : <p className="muted">Nobody found.</p> : null}
        {who ? <><div className="row mt" style={{ flexWrap: 'wrap' }}><label className="small">Role <select value={role} onChange={e => setRole(e.target.value)}>{d.roles.map(x => <option key={x.key} value={x.key}>{x.name}</option>)}</select></label>
          <label className="small">Place <select value={state} onChange={e => { setState(e.target.value); setCities([]); }}><option value="">All India</option>{(states.data ?? []).map(x => <option key={x.code} value={x.code}>{x.name}</option>)}</select></label></div>
          {state && near.data ? <fieldset className="mt"><legend className="small">Only these cities and districts (none: the whole state)</legend><div style={{ maxHeight: 200, overflowY: 'auto' }}>{near.data.map(x => <label key={x.id} className="small" style={{ display: 'inline-flex', gap: 6, alignItems: 'center', marginRight: 14, minHeight: 32 }}><input type="checkbox" checked={cities.includes(x.id)} onChange={e => setCities(e.target.checked ? [...cities, x.id] : cities.filter(y => y !== x.id))} />{x.name}</label>)}</div></fieldset> : null}
          <div className="row mt"><button className="btn" disabled={s.busy} onClick={() => s.save(`${who.handle}: ${roleName}, ${!state ? 'all of India' : cities.length ? `${cities.length} in ${place}` : place}.${who.role !== 'user' ? ` This replaces “${who.role.replace(/_/g, ' ')}”.` : ''}`, reason => api(`/admin/shop/staff/${encodeURIComponent(who.id)}`, { method: 'PUT', body: { role, states: state ? [state] : [], districts: cities, reason } }), () => { setWho(null); setHits(null); setFind(''); setCities([]); setState(''); r.reload(); })}>Review and save</button></div></> : null}
        <p className="note">To take a role away, choose another role on the <a href="#/users">Users</a> page. Own roles: <a href="#/roles">Roles</a>.</p></div> : null}</>; }}</Gate></Card>;
}

function Today({ h, go }: { h: Home; go: (desk: string) => void }) {
  return h.tiles.length ? <div className="kpis">{h.tiles.map(t => <button key={t.name} className="kpi" style={{ textAlign: 'left', cursor: t.desk ? 'pointer' : 'default' }} disabled={!t.desk} onClick={() => t.desk && go(t.desk)}><span className="kpi-l">{t.name}</span><strong>{cellText(t.value) || NOT_SET}</strong>{t.note ? <span className="kpi-s">{t.note}</span> : null}</button>)}</div> : <KIT.Card><p className="muted">Nothing is waiting.</p></KIT.Card>;
}

const BUILT: Record<string, () => React.ReactNode> = { '@places': Places, '@switches': Switches, '@must': Must, '@staff': Staff, reports: ShopReports };
export function ShopDesk() {
  const r = useApi<Home>('/admin/shop'); const [tab, setTab] = useState(''); const [sub, setSub] = useState(''); const [hash, setHash] = useState(location.hash);
  useEffect(() => { const f = () => setHash(location.hash); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  useEffect(() => { const k = deskOf(hash)?.[0]; const to = k && r.data ? tabsOf(r.data).find(x => x.desks.some(d => d.key === k)) : null; if (k && to) { setTab(to.key); setSub(k); } }, [hash, r.data]);      // opened from the search bar
  return <KIT.Gate rs={[r]}>{() => { const h = r.data!; const tabs = tabsOf(h); const t = tabs.find(x => x.key === tab) ?? tabs[0]; if (!t) return <KIT.Card><p className="muted">Your role has no desk here.</p></KIT.Card>;
    const desk = t.desks.find(d => d.key === sub) ?? t.desks[0]; const Own = desk ? BUILT[desk.key] : null;
    return <div className="grid" style={{ gap: 14 }}>
      {h.on ? null : <p className="small" role="status">The shop is off. Nobody sees it. Here you prepare the opening.</p>}
      <div className="row" role="tablist" aria-label="Shop" style={{ flexWrap: 'wrap' }}>{tabs.map(x => <button key={x.key} role="tab" aria-selected={x === t} className={'btn sm' + (x === t ? '' : ' ghost')} onClick={() => { setTab(x.key); setSub(''); }}>{x.name}</button>)}</div>
      {t.desks.length > 1 ? <div className="row" style={{ flexWrap: 'wrap' }}>{t.desks.map(d => <button key={d.key} aria-pressed={d === desk} className={'btn sm' + (d === desk ? '' : ' ghost')} onClick={() => setSub(d.key)}>{d.name}</button>)}</div> : null}
      {desk?.key.startsWith('lift') ? <><LiftAsk /><LiftRides /><LiftAreas /></> : null}
      {t.key === 'today' ? <Hubs /> : null}
      {t.key === 'today' ? <RajiHelpers quiet /> : null}
      {t.key === 'today' ? <ParcelRules /> : null}{t.key === 'today' ? <RuleDesk /> : null}{t.key === 'today' ? <OrderTry /> : null}
      {t.key === 'today' ? <Today h={h} go={k => { const to = tabs.find(x => x.desks.some(d => d.key === k)); if (to) { setTab(to.key); setSub(k); } }} /> : Own ? <Own /> : desk ? <DeskView key={desk.key + (deskOf(hash)?.[1] ?? '')} desk={desk} /> : null}
    </div>; }}</KIT.Gate>;
}

type Hub = { id: string; name: string; main: string; town: string | null; products: number; units: number; low: number; open: boolean };
/** Quick-delivery hubs (shopHubs): each hub's own stock. Shown only when there is a hub. */
function Hubs() {
  const r = useApi<{ items: Hub[] }>('/admin/shop/hubs'); const xs = r.data?.items ?? [];
  if (!xs.length) return null;
  return <KIT.Card title="Quick-delivery hubs"><table className="tbl stack"><thead><tr><th>Hub</th><th>Town</th><th>Products counted</th><th>Units ready</th><th>Running low</th></tr></thead>
    <tbody>{xs.map(x => <tr key={x.id}><td><b>{x.name}</b>{x.open ? null : <div className="small muted">not open</div>}</td><td>{x.town ?? ''}</td><td>{x.products}</td><td>{x.units}</td><td>{x.low ? <b>{x.low}</b> : 0}</td></tr>)}</tbody></table></KIT.Card>;
}

type PRules = { forbidden: string[]; sizePaise: Record<string, number> };
const PSIZES = ['letter', 'small', 'medium', 'large'];
/** Parcel size and value (parcelSize, OFF): things that can't be sent, and the admin's extra price per size. Empty: no extra price. */
type Clash = { kind: string; scope: Record<string, unknown>; rules: string[]; counts: string };
/** Owner audit 20 Dec (shopRuleDesk, OFF: the server answers 404 and nothing shows). */
function RuleDesk() {
  const c = useApi<{ clashes: Clash[] }>('/admin/shop/fee-rules/clashes'); const [f, setF] = useState({ kind: 'delivery', store: '', base: '', metres: '' });
  const [out, setOut] = useState(''); const [sid, setSid] = useState(''); const [days, setDays] = useState('7');
  if (!c.data) return c.error ? <Off r={c} /> : <p className="muted" role="status">Loading…</p>;
  const run = async (fn: () => Promise<unknown>) => { try { setOut(JSON.stringify(await fn(), null, 1)); } catch (e: any) { setOut(e?.message ?? 'Could not do that'); } };
  const tryIt = () => run(() => api('/admin/shop/fee-rules/try', { method: 'POST', body: { kind: f.kind, where: f.store ? { store: f.store } : {}, base: Math.round(Number(f.base || 0) * 100), metres: Number(f.metres || 0) } }));
  return <KIT.Card title="Fee rules: clashes, try a fee, a store's money, delivery earnings">
    {c.data.clashes.length ? <ul className="small">{c.data.clashes.map(x => <li key={x.rules.join()}>{codeWord(x.kind)}: rules {x.rules.join(' and ')} name the same places; {x.counts} counts</li>)}</ul> : <p className="small muted">No two rules clash.</p>}
    <div className="row mt">{(['kind', 'store', 'base', 'metres'] as const).map(k => <label key={k} className="small">{({ kind: 'Fee', store: 'Store ID', base: 'Order ₹', metres: 'Metres' })[k]}<input className="input" value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>)}
      <button className="btn" onClick={tryIt}>Try</button></div>
    <div className="row mt"><label className="small">Store ID<input className="input" value={sid} onChange={e => setSid(e.target.value.trim())} /></label><label className="small">Days<input className="input" inputMode="numeric" value={days} onChange={e => setDays(e.target.value.replace(/\D/g, ''))} /></label>
      <button className="btn" disabled={!sid} onClick={() => run(() => api(`/admin/shop/stores/${encodeURIComponent(sid)}/reconcile?days=${days || 7}`))}>Store's money</button>
      <button className="btn" onClick={() => run(() => api(`/admin/shop/driver-earnings?days=${days || 7}`))}>Delivery earnings</button></div>
    {out ? <pre className="small" aria-live="polite" style={{ whiteSpace: 'pre-wrap', maxHeight: 320, overflow: 'auto' }}>{out}</pre> : null}
  </KIT.Card>;
}

function ParcelRules() {
  const r = useApi<PRules>('/admin/shop/parcel-rules'); const [words, setWords] = useState<string | null>(null); const [p, setP] = useState<Record<string, string> | null>(null); const [msg, setMsg] = useState('');
  if (!r.data) return <Quiet r={r} title="Parcels" />;
  const w = words ?? r.data.forbidden.join(', '), pr = p ?? Object.fromEntries(PSIZES.map(k => [k, r.data!.sizePaise[k] != null ? String(r.data!.sizePaise[k] / 100) : '']));
  const save = async () => { try { await api('/admin/shop/parcel-rules', { method: 'PUT', body: { forbidden: w.split(',').map(x => x.trim()).filter(Boolean), sizePaise: Object.fromEntries(Object.entries(pr).filter(([, v]) => v.trim() !== '').map(([k, v]) => [k, Math.round(+v * 100)])) } }); setWords(null); setP(null); setMsg('Saved'); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Could not save'); } };
  return <KIT.Card title="Parcels: forbidden things and price per size"><label className="small">Things that can't be sent, with commas<input className="input" value={w} onChange={e => setWords(e.target.value)} /></label>
    <div className="row mt">{PSIZES.map(k => <label key={k} className="small">{k} (₹ more)<input className="input" inputMode="decimal" value={pr[k]} onChange={e => setP({ ...pr, [k]: e.target.value.replace(/[^0-9.]/g, '') })} /></label>)}</div>
    <div className="row mt"><button className="btn" onClick={save}>Save</button>{msg ? <span className="small muted" aria-live="polite">{msg}</span> : null}</div></KIT.Card>;
}
