/* VibeMap control centre (owner, 27 Dec): one page over the map parts that are there. Every switch is the same one as on All switches; the longer settings stay
   on their own pages and are linked from here. Google Maps is a second source under VibeMap. GET /admin/vibemap · PUT /admin/vibemap/switch · PUT /admin/connect/plugs/maps */
import { useState } from 'react';
import { sure } from '../Ask';
import { KIT } from '../App';
import { ApiError, api, useApi } from '../api';
import { helpFor, limitProblem, state, type Center, type Part, type Service } from '../vibeMap';

export function VibeMapPage() {
  const { Card, Pill, Toggle, Gate } = KIT;
  const r = useApi<Center>('/admin/vibemap');
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [per, setPer] = useState(''); const [why, setWhy] = useState('');
  const run = async (f: () => Promise<unknown>, ok: string) => {
    if (busy) return; setBusy(true); setMsg('');
    try { await f(); setMsg(ok); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); }
    r.reload(); setBusy(false);
  };
  const put = (key: string, on: boolean, yes = false) => api('/admin/vibemap/switch', { method: 'PUT', body: { key, on, sure: yes } });
  const flip = (p: Part) => run(async () => {
    try { await put(p.key, !p.on); } catch (e) {
      if (!(e instanceof ApiError) || e.code !== 'under_way') throw e;
      if (!await sure(`${e.message} Switch it off anyway?`)) throw new Error('Nothing was changed.');
      await put(p.key, false, true);
    }
  }, `${p.name} is ${p.on ? 'off' : 'on'}`);
  const line = (p: Part, note?: string | null) => <div key={p.key} className="frow"><div className="grow"><b>{p.name}</b>{note ? <small>{note}</small> : null}</div><Toggle label={p.name} on={p.on} disabled={busy} onClick={() => flip(p)} /></div>;
  return <Gate rs={[r]}>{() => {
    const d = r.data!, g = d.google, bad = per === '' ? '' : limitProblem(per);
    const tile = (s: Service) => { const st = state(s); const h = helpFor(s.id); return <Card key={s.id} title={s.name} extra={<Pill tone={st.tone}>{st.word}</Pill>}>
      <p className="muted small">{s.does}.{s.why ? ` ${s.why}.` : ''}</p>
      {s.switches.map(p => line(p))}
      {s.use ? <p className="small">Today: {s.use.calls.toLocaleString('en-IN')} questions, {s.use.failures.toLocaleString('en-IN')} without an answer{s.use.ms != null ? `, usually ${s.use.ms} ms` : ''}{s.use.here ? ' (this server only)' : ''}</p> : null}
      <p className="small">{h.map(([to, name], i) => <span key={to + name}>{i ? ' · ' : ''}<a className="link" href={to}>{name}</a></span>)}</p></Card>; };
    return <>
      {msg ? <p className="note" role="status">{msg}</p> : null}
      <Card title="Now" extra={<Pill tone={d.problems.length ? 'red' : 'mint'}>{d.problems.length ? `${d.problems.length} to look at` : 'nothing wrong found'}</Pill>}>
        <p className="small">On the way: <b>{d.running.orders}</b> orders · <b>{d.running.rides}</b> rides · <b>{d.running.live}</b> live locations in chats. Only the numbers: nobody here sees who or where.</p>
        {d.problems.map(p => <p key={p.say} className="small" role="alert">{p.say}</p>)}
        <p className="muted small">RAJI's desk shows the same list. A switch here is for everybody; for one state, city, plan or person use <a className="link" href="#/switches">All switches</a>.</p>
      </Card>
      <div className="grid g2">{d.services.map(tile)}</div>
      <Card title="Google Maps, the second source" extra={<Pill tone={g.master.on ? 'mint' : 'gray'}>{g.master.on ? 'on' : 'off'}</Pill>}>
        <p className="note">VibeMap always answers first. Google is asked only for what our own map doesn't know, and Google charges your account for it. Its answers carry the words “Google Maps” and are shown as names: its rules don't allow them on another map.
          Google's own map inside the app is not built.</p>
        <p className="small">Key: <b>{g.key ? 'saved' : 'none'}</b> (<a className="link" href="#/plugs">All keys</a>) · Today: <b>{g.today}</b>{g.perDay ? ` of ${g.perDay}` : ''} questions, {g.failures} without an answer{g.here ? ' (this server only)' : ''}
          {g.emergency ? ' · all outside services are stopped' : ''} · Money limits: <a className="link" href="#/connect">Vibe Connect</a></p>
        <div className="festform">
          <label htmlFor="vm-day">Questions a day, at most</label><input id="vm-day" inputMode="numeric" value={per} placeholder={g.perDay ? String(g.perDay) : 'none: Google is not asked'} onChange={e => setPer(e.target.value)} />
          <label htmlFor="vm-why">Reason</label><input id="vm-why" value={why} maxLength={200} onChange={e => setWhy(e.target.value)} />
        </div>
        <div className="row"><button type="button" className="btn sm" disabled={busy || per === '' || !!bad || why.trim().length < 3}
          onClick={() => run(async () => { await api('/admin/connect/plugs/maps', { method: 'PUT', body: { dailyCallQuota: Number(per), reason: why.trim() } }); setPer(''); setWhy(''); }, 'Saved successfully.')}>Save the limit</button>{bad ? <span className="small" role="alert">{bad}</span> : null}</div>
        {line(g.master)}{g.parts.map(p => line(p, p.stop ? `Not asked: ${p.stop.charAt(0).toLowerCase()}${p.stop.slice(1)}` : 'Asked when our own map has no answer'))}
      </Card>
      <Card title="Last changes">{d.changes.length ? <table className="tbl"><tbody>{d.changes.map((c, i) => <tr key={i}><td>{new Date(c.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</td><td>{c.by}</td><td>{c.detail || c.what}</td></tr>)}</tbody></table> : <p className="muted small">No change yet.</p>}
        <p className="small"><a className="link" href="#/audit">Change history</a></p></Card>
    </>; }}</Gate>;
}
