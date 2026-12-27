/* Avatars, one card for staff on Studio Tools: the invented people we ship and their rights, own avatars as numbers, the 3D workshop (avatarWorkshop, OFF, not installed by default), checks with what to do, time, room, and the list of parts.
   Server: look_checks.py, people3d.py, rights.py. Staff see no own face here: the server has no way to give one. */
import { useCallback, useEffect, useState } from 'react';
import { KIT, useMay } from '../App';
import { sure } from '../Ask';
import { Off, SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';
import { NOW, VALUES, costOf, jobState, nextStep, rightsOf, size, sums, valueOf, waiting, type Board, type Check, type Job, type Shop } from '../avatarDesk';
import { codeWord } from '../plainWords';
import { MyAvatarCard } from './MyAvatarCard';
import { StaffPicture, saveStaffFile } from './StaffPicture';

const TABS = ['People', 'Own avatars', 'Pictures and sounds', 'Workshop', 'Checks', 'Time and room', 'All parts'] as const; type Tab = (typeof TABS)[number];
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
/** Each line says in words whether it is fine; what to do stands under a finding. */
export function Checks({ rows, all }: { rows: Check[]; all?: boolean }) {
  const bad = rows.filter(r => !r.ok), show = all ? rows : bad;
  return <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>{all ? null : <li>{rows.length - bad.length} of {rows.length} checks are fine</li>}{show.map(r => <li key={r.key}>{r.ok ? 'Fine: ' : <b>Look at this: </b>}{r.says}{r.todo ? <div className="muted">{r.todo}</div> : null}</li>)}</ul>;
}

export function AvatarDesk() {
  const { Card } = KIT; const may = useMay(); const [tab, setTab] = useState<Tab>('People'); const b = useApi<Board>('/admin/look-checks'); const s = useApi<Shop>('/admin/people3d');
  const live = tab === 'Workshop' && !!s.data?.jobs.some(j => j.status === 'queued' || j.status === 'running'); const { reload } = s; useEffect(() => { if (!live) return; const z = setInterval(reload, 5000); return () => clearInterval(z); }, [live, reload]);
  const edit = may('config'); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const go = useCallback(async (f: () => Promise<unknown>, ok = 'Saved successfully.') => { setBusy(true); setMsg(null); try { await f(); setMsg(ok); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } }, []);
  const p = { busy, edit, go };
  return <Card title="Avatars"><div className="row" role="tablist" style={{ flexWrap: 'wrap', gap: 8 }}>{TABS.map(t => <button key={t} role="tab" aria-selected={t === tab} className={'btn sm' + (t === tab ? '' : ' ghost')} onClick={() => { setTab(t); setMsg(null); }}>{t}</button>)}</div>
    {msg ? <p className="small" role="status">{msg}</p> : null}<div className="mt">
      {tab === 'Own avatars' ? <Own b={b.data} /> : tab === 'Workshop' || tab === 'Time and room' ? (s.error ? <Off r={s} /> : !s.data ? <p className="muted" role="status">Loading…</p> : tab === 'Workshop' ? <Workshop s={s.data} reload={s.reload} {...p} /> : <Room s={s.data} />)
        : b.error ? <Off r={b} /> : !b.data ? <p className="muted" role="status">Loading…</p> : tab === 'People' ? <People b={b.data} /> : tab === 'Pictures and sounds' ? <Shipped b={b.data} /> : tab === 'Checks' ? <Found b={b.data} reload={b.reload} {...p} /> : <Parts b={b.data} />}</div></Card>;
}
type Do = { busy: boolean; edit: boolean; go: (f: () => Promise<unknown>, ok?: string) => Promise<boolean> };

const Rights = () => { const may = useMay(); return may('rights') || may('rights.read') ? <a className="btn sm ghost" href="#/rights">Open Rights records</a> : null; };
const None = () => <p className="note">The list of what we ship is not written in this version yet, so there is nothing to show here.</p>;
function People({ b }: { b: Board }) {
  const { Pill } = KIT; if (!b.written) return <None />;
  return <><p className="muted small">Invented people of 18 to 30, drawn by us. {b.rule}</p><p className="small">{b.enforced ? 'Only a person whose rights are approved may be offered in the app.' : 'Rights are not asked at the moment: every person may be offered.'} <Rights /></p>
    {b.people.length ? <div className="grid g2">{b.people.map(x => { const [w, tone] = rightsOf(x.status); return <div key={x.id} className="row" style={{ alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>{x.pictures ? <StaffPicture path={`/admin/look-checks/people/${encodeURIComponent(x.id)}/picture`} alt={x.says} /> : null}
      <div className="grow" style={{ flex: '1 1 200px', minWidth: 'min(200px, 100%)' }}><b>{codeWord(x.id)}</b> <Pill tone={tone}>{w}</Pill><div className="small">{x.says}</div><div className="muted small">Age {x.age}{x.version ? `, version ${x.version}` : ''}{x.checked ? `, checked ${x.checked}` : ''}{x.fromWorkshop ? ', newest drawing from the workshop' : ''}</div><Checks rows={x.rows} /></div></div>; })}</div> : <p className="muted">No invented person is in this version.</p>}</>;
}
function Own({ b }: { b: Board | null | undefined }) {
  return <><MyAvatarCard /><p className="small">{b?.own ? `How near they came to the photos: good ${b.own.good}, fair ${b.own.fair}, weak ${b.own.weak}.` : 'How near they came to the photos is shown as numbers from ten avatars on, and only while each number is none or at least three. So no number points at one person.'}</p>
    <div className="row wrap"><a className="btn sm ghost" href="#/rjiai">Clips a month for each plan: RAJI, Limits</a><a className="btn sm ghost" href="#/privacy">Agreements and privacy</a></div></>;
}
function Shipped({ b }: { b: Board }) {
  if (!b.written) return <None />;
  return <><p className="muted small">Pictures, letters and sounds in the app and on our pages, with where they come from. Each has a rights record; a line without a known origin can’t be approved.</p><Rights />
    <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>What</th><th>Kind</th><th>Files</th><th>Licence</th></tr></thead><tbody>{b.records.map(x => <tr key={x.id}><td>{x.title}{x.note ? <div className="muted small">{x.note}</div> : null}</td><td>{codeWord(x.type)}</td><td>{x.files}</td><td>{x.licence === 'unknown' ? <b>Not known yet</b> : x.licence}</td></tr>)}</tbody></table></div></>;
}

function Workshop({ s, reload, busy, edit, go }: { s: Shop; reload: () => void } & Do) {
  const { Pill, Toggle } = KIT; const [typed, setTyped] = useState<Record<string, string>>({}); const [who, setWho] = useState(''); const [as, setAs] = useState<string[]>(['png']); const [poses, setPoses] = useState<string[]>(['plain']); const [move, setMove] = useState('');
  const paths = useApi<{ enginePaths: Record<string, { bin: string; model: string }> }>(edit ? '/admin/rji/studio' : null); const [place, setPlace] = useState<{ bin: string; model: string } | null>(null); const at = place ?? paths.data?.enginePaths.people3d ?? { bin: '', model: '' };
  const act = async (f: () => Promise<unknown>, ok?: string) => { if (await go(f, ok)) { reload(); return true; } return false; };
  const rule = (v: Record<string, unknown>) => act(() => api('/admin/studio/desk', { method: 'PUT', body: v })); const add = (body: Record<string, unknown>) => act(() => api('/admin/people3d/jobs', { method: 'POST', body }), 'It waits for its turn');
  const flip = (list: string[], x: string, set: (v: string[]) => void) => set(list.includes(x) ? list.filter(y => y !== x) : [...list, x]); const step = nextStep(s); const here = s.people.filter(x => x.here); const person = who || here[0]?.id || '';
  return <><p className="muted small">Draws our own invented people on our own server with a free program. Nothing is installed by us and nothing is fetched. A result publishes nothing: it waits for a person’s eye, then goes the usual way through the app’s files and Rights records.</p>
    <SwitchHere k="avatarWorkshop" />{step ? <p className="note">{step}</p> : null}{s.installed && waiting(s) ? <p className="small" role="status">{waiting(s)}</p> : null}
    {s.test ? <p className="small">Test picture, {when(s.test.at)}: {s.test.ok ? `made in ${s.test.sec} seconds${s.test.looked ? ', called good' : s.test.looked === false ? ', called wrong' : ', nobody has looked at it yet'}` : `did not work. ${s.test.why ?? ''}`}</p> : null}
    {edit ? <><div className="frow"><label className="small">The program<input value={at.bin} maxLength={400} placeholder="/srv/rji-engines/bin/rji-people3d" onChange={e => setPlace({ ...at, bin: e.target.value })} /></label><label className="small">Its folder<input value={at.model} maxLength={400} placeholder="/srv/rji-engines/people3d" onChange={e => setPlace({ ...at, model: e.target.value })} /></label>
        <button className="btn sm" disabled={busy || !place || !at.bin.trim() || !at.model.trim()} onClick={() => void act(() => api('/admin/rji/studio', { method: 'PUT', body: { people3dEngine: { bin: at.bin.trim(), model: at.model.trim() } } }), 'Saved. Now make the test picture.').then(ok => { if (ok) { setPlace(null); paths.reload(); } })}>Save</button>
        <button className="btn sm ghost" disabled={busy || !s.installed} onClick={() => void add({ do: 'test' })}>Make the test picture</button></div>
      <h4>Draw a person</h4>{!s.on || !s.ready || !here.length ? <p className="muted small">This opens when the workshop is on{here.length ? '' : ' and the program knows our people'}.</p> : <div className="grid" style={{ gap: 8 }}><label className="small">Who <select value={person} onChange={e => setWho(e.target.value)}>{here.map(x => <option key={x.id} value={x.id}>{codeWord(x.id)}: {x.says}</option>)}</select></label>
        <fieldset><legend className="small">Files</legend><div className="row wrap">{s.kinds.map(k => <label key={k} className="row small"><input type="checkbox" checked={as.includes(k)} onChange={() => flip(as, k, setAs)} /> {k.toUpperCase()}</label>)}</div></fieldset>
        <fieldset><legend className="small">Poses</legend><div className="row wrap">{s.poses.map(k => <label key={k} className="row small"><input type="checkbox" checked={poses.includes(k)} onChange={() => flip(poses, k, setPoses)} /> {codeWord(k)}</label>)}</div></fieldset>
        {s.moves.length ? <label className="small">Movement <select value={move} onChange={e => setMove(e.target.value)}><option value="">None</option>{s.moves.map(k => <option key={k} value={k}>{codeWord(k)}</option>)}</select></label> : null}
        <div><button className="btn sm" disabled={busy || !as.length || !poses.length} onClick={() => void add({ do: 'make', person, as, poses, move })}>Draw</button> <span className="muted small">{s.today} of {String(s.rules.people3dPerDay)} today</span></div></div>}</> : null}
    <h4>Work</h4>{s.jobs.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Person</th><th>State</th><th>Checks</th><th>Files</th><th /></tr></thead><tbody>{s.jobs.map(j => <Row key={j.id} j={j} edit={edit} busy={busy} act={act} again={() => void add({ do: j.do, person: j.person, as: j.as, poses: j.poses, move: j.move })} />)}</tbody></table></div> : <p className="muted">Nothing was drawn here yet.</p>}
    <h4>Its limits</h4><div style={{ overflowX: 'auto' }}><table className="tbl"><tbody><tr><td>Only at night, 1 to 5 in India</td><td className="r"><Toggle label="Only at night" on={s.rules.people3dNight === true} disabled={busy || !edit} onClick={() => void rule({ people3dNight: !s.rules.people3dNight })} /></td></tr>
      <tr><td>Draws with<div className="muted small">After a change the test picture has to be made again.</div></td><td className="r"><select aria-label="Draws with" disabled={busy || !edit} value={String(s.rules.people3dDevice)} onChange={e => void rule({ people3dDevice: e.target.value })}><option value="cpu">The normal processor</option><option value="gpu">A graphics card</option></select></td></tr>
      {VALUES.map(([k, l]) => <tr key={k}><td>{l}</td><td className="r"><input aria-label={l} type="number" min={s.limits[k]?.[0]} max={s.limits[k]?.[1]} style={{ width: 90 }} disabled={busy || !edit} value={typed[k] ?? String(s.rules[k])} onChange={e => setTyped({ ...typed, [k]: e.target.value })}
        onBlur={() => { if (typed[k] === undefined || typed[k] === String(s.rules[k])) return; const r = valueOf(l, typed[k], s.limits[k]); void (r.bad ? go(() => Promise.reject(new Error(r.bad))) : rule({ [k]: r.v }).then(ok => { if (ok) setTyped({}); })); }} /></td></tr>)}</tbody></table></div>
    <p className="muted small">Memory free now: {s.memoryGb === null ? 'not known on this machine' : `${s.memoryGb} GB`}. <Pill tone="gray">{`Space free: ${s.room.freeGb} GB`}</Pill></p></>;
}
function Row({ j, edit, busy, act, again }: { j: Job; edit: boolean; busy: boolean; act: (f: () => Promise<unknown>, ok?: string) => Promise<boolean>; again: () => void }) {
  const { Pill } = KIT; const [w, tone] = jobState(j); const [why, setWhy] = useState(''); const u = `/admin/people3d/jobs/${j.id}`; const say = (d: string, ok: string) => void act(() => api(u, { method: 'POST', body: { do: d, why } }), ok); const over = j.status !== 'queued' && j.status !== 'running';
  return <tr><td><b>{codeWord(j.person)}</b><div className="muted small">{j.do === 'test' ? 'Test picture' : j.poses.map(codeWord).join(', ')}, {when(j.at)}, {j.by}</div>{edit && j.files?.some(f => f.name.endsWith('.png')) ? <StaffPicture path={`${u}/file/${j.files.find(f => f.name.endsWith('.png'))!.name}`} alt={`${codeWord(j.person)}, as drawn`} h={90} /> : null}</td>
    <td><Pill tone={tone}>{w}</Pill>{j.progress ? ` ${Math.round(j.progress * 100)}%` : ''}{j.error ? <div className="small">{j.error}</div> : null}{j.log ? <code className="small">{j.log}</code> : null}{j.why ? <div className="small">{j.why}</div> : null}{j.sec ? <div className="muted small">{Math.round(j.sec)} seconds</div> : null}</td>
    <td>{j.checks ? <Checks rows={j.checks} /> : null}</td><td>{j.files?.map(f => <div key={f.name}>{edit ? <button className="btn sm ghost" onClick={() => void act(() => saveStaffFile(`${u}/file/${f.name}`, f.name), 'Saved to your computer')}>{f.name}</button> : f.name} <span className="muted small">{size(f.bytes)}</span></div>)}</td>
    <td className="r">{!edit ? null : !over ? <button className="btn sm ghost" disabled={busy} onClick={() => void act(() => api(`/admin/studio/work/${j.id}/stop`, { method: 'POST' }), 'Stopped')}>Stop</button> : <div className="row wrap" style={{ gap: 6 }}>{j.status === 'done' ? <><button className="btn sm" disabled={busy} onClick={() => say('ok', j.do === 'test' ? 'Good. The switch can go on now.' : 'Marked as good. Nothing was published.')}>Good</button><input aria-label="What should be mended" placeholder="What should be mended" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm ghost" disabled={busy || why.trim().length < 3} onClick={() => say('mend', 'Kept')}>Needs mending</button></> : null}
      <button className="btn sm ghost" disabled={busy} onClick={again}>Draw again</button><button className="btn sm ghost" disabled={busy} onClick={async () => { if (await sure('Throw this drawing and its files away?')) say('drop', 'Thrown away'); }}>Throw away</button></div>}</td></tr>;
}

function Found({ b, reload, busy, edit, go }: { b: Board; reload: () => void } & Do) {
  const rows = sums(b.days); const [n, setN] = useState(20); const seen = (f: NonNullable<Board['festivals']>['toMend'][number]) => void go(() => api('/admin/look-checks/seen', { method: 'POST', body: { kind: 'festival', id: f.id, look: f.look, ok: true } }), 'Kept with your name').then(() => reload());
  return <><h4>Films and 3D people, last 30 days</h4>{rows.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Kind</th><th>Check</th><th>Fine</th><th>Look at this</th></tr></thead><tbody>{rows.map(r => <tr key={r.kind + r.key}><td>{r.kind}</td><td>{codeWord(r.key)}</td><td>{r.fine}</td><td>{r.look}</td></tr>)}</tbody></table></div> : <p className="muted">Nothing was checked yet.</p>}<p className="muted small">Numbers only: no name, no account, no film.</p>
    <h4>Festivals</h4>{!b.festivals ? <p className="muted">The festival looks are not in this version.</p> : <><p className="small">A person has looked at {b.festivals.looked} of {b.festivals.all}. It says that somebody looked, not that it is right. <a className="link" href="#/festivals">Open Festivals</a></p>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><tbody>{b.festivals.toMend.slice(0, n).map(f => <tr key={f.id}><td><b>{f.name}</b><Checks rows={f.rows} all /></td><td className="r">{edit && f.rows.some(r => r.key === 'person') ? <button className="btn sm ghost" disabled={busy} onClick={() => seen(f)}>I have looked at it</button> : null}</td></tr>)}</tbody></table></div>
      {b.festivals.toMend.length > n ? <button className="btn sm ghost" onClick={() => setN(n + 50)}>Show more</button> : null}</>}</>;
}
function Room({ s }: { s: Shop }) {
  return <><h4>Work of the server, last 30 days</h4>{s.took.length ? <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>What</th><th>How many</th><th>Minutes</th><th>Did not work</th>{s.money ? <th>Cost</th> : null}</tr></thead><tbody>{s.took.map(x => <tr key={x.what}><td>{x.what}</td><td>{x.n}</td><td>{x.min}</td><td>{x.failed}</td>{s.money ? <td>{costOf(x.min, s.hourPaise)}</td> : null}</tr>)}{s.money && s.took.length > 1 ? <tr><td><b>Together</b></td><td>{s.took.reduce((n, x) => n + x.n, 0)}</td><td>{Math.round(s.took.reduce((n, x) => n + x.min, 0) * 10) / 10}</td><td>{s.took.reduce((n, x) => n + x.failed, 0)}</td><td><b>{costOf(s.took.reduce((n, x) => n + x.min, 0), s.hourPaise)}</b></td></tr> : null}</tbody></table></div> : <p className="muted">No work was finished yet.</p>}
    {!s.money ? <p className="muted small">What it costs is shown to staff who may read Finance.</p> : s.hourPaise ? <p className="muted small">Minutes times the price of an hour that was typed on the page of costs: {costOf(60, s.hourPaise)}.</p> : <p className="muted small">The cost is not known: nobody typed a price for an hour of server work yet.</p>}
    <p className="small">Files of the workshop: {s.room.files} files, {size(s.room.bytes)}. Free on the server: {s.room.freeGb} GB; new work waits below {s.diskLeftGb} GB.</p>
    <div className="row wrap" style={{ gap: 8 }}><a className="btn sm ghost" href="#/costs">What an hour of it costs</a><a className="btn sm ghost" href="#/retention">How many days files stay</a><a className="btn sm ghost" href="#/userapp">Values of own avatars</a></div></>;
}
function Parts({ b }: { b: Board }) {
  const { Pill } = KIT; const keys = [...new Set(b.parts.map(p => p.key).filter(Boolean))];
  return <><p className="muted small">What each part does and whether it is in this version. “Needs the program” means that the code is here and waits for the program on the server.</p><div style={{ overflowX: 'auto' }}><table className="tbl"><tbody>{b.parts.map(p => { const [w, tone] = NOW[p.now]; return <tr key={p.n}><td>{p.n}</td><td><b>{p.name}</b><div className="small">{p.line}</div><div className="muted small">{p.group}</div></td><td><Pill tone={tone}>{w}</Pill></td><td className="r">{p.now === 'later' ? null : <a className="link" href={`#/${p.page}`}>Open</a>}</td></tr>; })}</tbody></table></div>
    <h4>Their switches</h4><SwitchHere k={keys} /></>;
}
