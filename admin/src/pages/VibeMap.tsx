/* VibeMap control centre (owner, 27 Dec): one page over the map parts that are there. Every switch is the same one as on All switches; the longer settings stay
   on their own pages and are linked from here. Google Maps is a second source under VibeMap. GET /admin/vibemap · PUT /admin/vibemap/switch · PUT /admin/connect/plugs/maps */
import { useState } from 'react';
import { sure } from '../Ask';
import { KIT } from '../App';
import { ApiError, api, useApi } from '../api';
import { APPS, HELP, budgetBuys, helpFor, limitProblem, paise, rupees, state, type Center, type Part, type Service } from '../vibeMap';

export function VibeMapPage() {
  const { Card, Pill, Toggle, Gate } = KIT;
  const r = useApi<Center>('/admin/vibemap'); const [days, setDays] = useState(1); const rep = useApi<{ lines: string[] }>(`/admin/vibemap/report?days=${days}`);
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [per, setPer] = useState(''); const [why, setWhy] = useState(''); const [price, setPrice] = useState(''); const [month, setMonth] = useState('');
  const [part, setPart] = useState('search'); const [where, setWhere] = useState('city'); const [name, setName] = useState('');
  const run = async (f: () => Promise<unknown>, ok: string) => {
    if (busy) return; setBusy(true); setMsg('');
    try { await f(); setMsg(ok); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); }
    r.reload(); setBusy(false);
  };
  const put = (key: string, on: boolean, yes = false) => api('/admin/vibemap/switch', { method: 'PUT', body: { key, on, sure: yes } });
  const source = (service: string, way: string, n: string, on: boolean | null) => run(() => api('/admin/vibemap/source', { method: 'PUT', body: { service, where: way, name: n, on } }), 'Saved successfully.');
  const flip = (p: Part) => run(async () => {
    try { const x = await put(p.key, !p.on) as { approvalRequired?: boolean }; if (x?.approvalRequired) throw new Error('Sent for approval. A second person of the finance staff says yes in Approvals; until then Google is not asked.'); } catch (e) {
      if (!(e instanceof ApiError) || e.code !== 'under_way') throw e;
      if (!await sure(`${e.message} Switch it off anyway?`)) throw new Error('Nothing was changed.');
      await put(p.key, false, true);
    }
  }, `${p.name} is ${p.on ? 'off' : 'on'}`);
  const line = (p: Part, note?: string | null) => <div key={p.key} className="frow"><div className="grow"><b>{p.name}</b>{note ? <small>{note}</small> : null}</div><Toggle label={p.name} on={p.on} disabled={busy} onClick={() => flip(p)} /></div>;
  return <Gate rs={[r]}>{() => {
    const d = r.data!, g = d.google, bad = (per === '' ? '' : limitProblem(per)) || ((price && paise(price) == null) || (month && paise(month) == null) ? 'Type an amount in rupees, like 0.50' : '');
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
      <Card title="A second map source" extra={<Pill tone={g.master.on ? 'mint' : 'gray'}>{g.master.on ? 'on' : 'off'}</Pill>}>
        <p className="note">VibeMap always answers first. Google is asked only for what our own map doesn't know, and Google charges your account for it. Its answers carry the words “Google Maps” and are shown as names: its rules don't allow them on another map.
          Google's own map inside the app is not built.</p>
        <p className="small">Key: <b>{g.key ? 'saved' : 'none'}</b> (<a className="link" href="#/plugs">All keys</a>) · Today: <b>{g.today}</b>{g.perDay ? ` of ${g.perDay}` : ''} questions, {g.failures} without an answer{g.here ? ' (this server only)' : ''}
          {g.emergency ? ' · all outside services are stopped' : ''} · Money limits: <a className="link" href="#/connect">Vibe Connect</a></p>
        <div className="festform">
          <label htmlFor="vm-day">Questions a day, at most</label><input id="vm-day" inputMode="numeric" value={per} placeholder={g.perDay ? String(g.perDay) : 'none: Google is not asked'} onChange={e => setPer(e.target.value)} />
          <label htmlFor="vm-price">Price of one question (₹)</label><input id="vm-price" inputMode="decimal" value={price} placeholder={g.price ? String(g.price / 100) : 'from Google’s price list'} onChange={e => setPrice(e.target.value)} />
          <label htmlFor="vm-month">Budget for a month (₹)</label><input id="vm-month" inputMode="decimal" value={month} placeholder={g.perMonth ? String(g.perMonth / 100) : 'none: Google is not asked'} onChange={e => setMonth(e.target.value)} />
          <label htmlFor="vm-why">Reason</label><input id="vm-why" value={why} maxLength={200} onChange={e => setWhy(e.target.value)} />
        </div>
        <div className="row"><button type="button" className="btn sm" disabled={busy || (!per && !price && !month) || !!bad || why.trim().length < 3}
          onClick={() => run(async () => { await api('/admin/connect/plugs/maps', { method: 'PUT', body: { ...(per ? { dailyCallQuota: Number(per) } : {}), ...(price ? { callCostPaise: paise(price) } : {}), ...(month ? { monthlySpendCapPaise: paise(month) } : {}), reason: why.trim() } }); setPer(''); setPrice(''); setMonth(''); setWhy(''); }, 'Saved successfully.')}>Save the limits</button>{bad ? <span className="small" role="alert">{bad}</span> : null}</div>
        <p className="small">This month: <b>{rupees(g.month)}</b>{g.perMonth ? ` of ${rupees(g.perMonth)}` : ''}{g.price && g.perMonth ? `. The budget pays for about ${budgetBuys(g.perMonth, g.price).toLocaleString('en-IN')} questions` : ''} · Second person: <b>{g.agreed ? 'said yes to these limits' : g.waiting ? `asked by ${g.waiting.by}, no answer yet` : 'not asked yet'}</b></p>
        {line(g.master, g.agreed ? null : 'Switching on asks a second person first')}{g.parts.map(p => line(p, p.stop ? `Not asked: ${p.stop.charAt(0).toLowerCase()}${p.stop.slice(1)}` : 'Asked when our own map has no answer'))}
      </Card>
      <Card title="Another source for a town, a state or an app" extra={<Pill tone="gray">{g.choices.length ? String(g.choices.length) : 'none'}</Pill>}>
        {g.choices.map(c => <div key={c.service + c.where + c.name} className="frow"><div className="grow"><b>{c.say}</b><small>{g.parts.find(p => p.id === c.service)?.name}: {c.on ? 'Google too' : 'VibeMap only'}</small></div>
          <button type="button" className="btn sm ghost" disabled={busy} onClick={() => source(c.service, c.where, c.name, null)}>As for everybody</button></div>)}
        <div className="festform">
          <label htmlFor="vm-part">Part</label><select id="vm-part" value={part} onChange={e => setPart(e.target.value)}>{g.parts.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
          <label htmlFor="vm-where">Where</label><select id="vm-where" value={where} onChange={e => { setWhere(e.target.value); setName(e.target.value === 'device' ? 'android' : ''); }}><option value="city">Town</option><option value="state">State</option><option value="device">App</option></select>
          <label htmlFor="vm-name">Name</label>{where === 'device' ? <select id="vm-name" value={name} onChange={e => setName(e.target.value)}>{APPS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select> : <input id="vm-name" value={name} maxLength={40} placeholder="As people have it in their profile" onChange={e => setName(e.target.value)} />}
        </div>
        <div className="row"><button type="button" className="btn sm" disabled={busy || name.trim().length < 2} onClick={() => source(part, where, name, true)}>Google too</button><button type="button" className="btn sm ghost" disabled={busy || name.trim().length < 2} onClick={() => source(part, where, name, false)}>VibeMap only</button></div>
      </Card>
      <Card title="Help">{HELP.map(([q, a]) => <details key={q}><summary>{q}</summary><p className="small">{a}</p></details>)}</Card>
      <Card title="Report"><div className="row">{([[1, 'Today'], [7, '7 days'], [30, '30 days']] as const).map(([n, w]) => <button key={n} type="button" className={`btn sm${days === n ? '' : ' ghost'}`} aria-pressed={days === n} onClick={() => setDays(n)}>{w}</button>)}</div>
        <Gate rs={[rep]}>{() => <>{rep.data!.lines.map(l => <p key={l} className="small">{l}</p>)}</>}</Gate></Card>
      <Card title="Last changes">{d.changes.length ? <table className="tbl"><tbody>{d.changes.map((c, i) => <tr key={i}><td>{new Date(c.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</td><td>{c.by}</td><td>{c.detail || c.what}</td></tr>)}</tbody></table> : <p className="muted small">No change yet.</p>}
        <p className="small"><a className="link" href="#/audit">Change history</a></p></Card>
    </>; }}</Gate>;
}
