// "Business API" (owner 15 Dec, preview board 5): the rules, limits and price model; on/off per business; an instant stop of every key; templates to review;
// reports from people. The switches themselves (bizApi and its four parts) are in the Feature Centre, like every other switch. Every change here is audited.
import { Many, Pick, PickAll } from './BulkBar';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, ApprovalPending, SWITCHED_OFF } from '../api';
import { Off } from '../TurnOn';
import { ask } from '../Ask';
import { MODELS, PURPOSE_WORDS, price, settingsProblem, toPaise, type BizApiSettings } from '../bizApi';
import { codeWord } from '../plainWords';

type Tpl = { id: string; name: string; lang: string; kind: string; text: string; business: string };
type View = { settings: BizApiSettings; templates: Tpl[]; businesses: { org: string; name: string; keys: number; on: boolean }[]; reports: { key: string; name?: string; reason?: string; at?: number }[] };
const str = (n: number | null) => n == null ? '' : String(n / 100);      // prices are typed in rupees, kept in paise

type Hook = { org: string; name: string; host: string; on: boolean; waiting: number; given: number; lastAt: number | null; why: string | null };
/** Messages to a business's own address that did not arrive (switch bizWebhooks; off: nothing is shown). */
function Hooks() {
  const r = useApi<{ items: Hook[]; keptDays: number }>('/admin/biz-api/hooks'); const xs = r.data?.items ?? []; if (r.error && !r.data) return r.error === SWITCHED_OFF ? null : <p className="small" role="alert">{r.error}</p>;
  const by = (id: string) => xs.find(x => x.org === id);
  return <><h4>Messages to businesses that did not arrive</h4><p className="small muted">Each is tried six times in about nine hours, then given up. Given-up ones are kept {r.data?.keptDays ?? 14} days and can be sent once more.</p>
    {!r.data ? <p className="muted">Loading…</p> : !xs.length ? <p className="muted">Everything arrived.</p> : <Many ids={xs.map(x => x.org)} name={id => by(id)?.name ?? id} done={r.reload} acts={[{ key: 'again', name: 'Send once more', no: id => (!by(id)?.given ? 'Nothing was given up' : !by(id)?.on ? 'Its address is switched off' : null), each: (id, reason) => api(`/admin/biz-api/hooks/${id}/again`, { method: 'POST', body: { reason: reason.slice(0, 200) } }) }]}>{p =>
      <div className="tablewrap"><table className="tbl"><thead><tr><PickAll p={p} /><th>Business</th><th className="num">Wait</th><th className="num">Given up</th><th>Last answer</th></tr></thead><tbody>{xs.map(x => <tr key={x.org}><Pick p={p} id={x.org} name={x.name} /><td><b>{x.name}</b><div className="small muted">{x.host || 'no address'}{x.on ? '' : ', off'}</div></td><td className="num">{x.waiting}</td><td className="num">{x.given}</td><td className="small">{x.why ?? ''}{x.lastAt ? `, ${new Date(x.lastAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' })}` : ''}</td></tr>)}</tbody></table></div>}</Many>}</>;
}
export function BizApiDesk() {
  const { Card, Toggle, Pill } = KIT; const v = useApi<View>('/admin/biz-api');
  const [msg, setMsg] = useState<string | null>(null), [busy, setBusy] = useState(false), [edit, setEdit] = useState<Record<string, string>>({});
  const run = async (f: () => Promise<unknown>) => { setBusy(true); setMsg(null); try { await f(); setMsg('Saved successfully.'); v.reload(); } catch (e) { setMsg(e instanceof ApprovalPending ? e.message : `Not saved: ${(e as Error).message}`); } finally { setBusy(false); } };
  if (v.error) return <Card title="Business API"><Off r={v} title="Business API" /></Card>;
  if (!v.data) return <Card title="Business API"><p className="muted">Loading…</p></Card>;
  const s = v.data.settings, f = { perKeyDay: edit.perKeyDay ?? String(s.perKeyDay), perMinute: edit.perMinute ?? String(s.perMinute), keysPerOrg: edit.keysPerOrg ?? String(s.keysPerOrg), msgPaise: edit.msgPaise ?? str(s.msgPaise), monthPaise: edit.monthPaise ?? str(s.monthPaise), slowReports: edit.slowReports ?? String(s.slowReports ?? 3), slowPerMinute: edit.slowPerMinute ?? String(s.slowPerMinute ?? 5) };
  const bad = settingsProblem(f), put = (body: Partial<BizApiSettings>) => run(() => api('/admin/biz-api/settings', { method: 'PUT', body }));
  const num = (k: keyof typeof f, label: string, hint: string) => <div className="frow"><div className="grow"><b>{label}</b><small>{hint}</small></div>
    <input aria-label={label} inputMode="decimal" maxLength={9} style={{ width: 110 }} value={f[k]} onChange={e => setEdit(x => ({ ...x, [k]: e.target.value }))} /></div>;
  return <Card title="Business API" extra={<Pill tone="gray">switches in Feature Centre</Pill>}>
    {msg ? <p className="note" role="status"><b>{msg}</b></p> : null}
    <h4>Rules</h4>
    <div className="frow"><div className="grow"><b>24-hour rule</b><small>On: after 24 hours since the person last wrote, a business may send only an approved template.</small></div>
      <Toggle disabled={busy} label="24-hour rule" on={s.rule24h} onClick={() => void put({ rule24h: !s.rule24h })} /></div>
    <div className="frow"><div className="grow"><b>Checked businesses only</b><small>On: only businesses our staff checked can make keys and send.</small></div>
      <Toggle disabled={busy} label="Checked businesses only" on={s.verifiedOnly} onClick={() => void put({ verifiedOnly: !s.verifiedOnly })} /></div>
    <div className="frow"><div className="grow"><b>Pause the whole API</b><small>On: no business can send; keys are kept.</small></div>
      <Toggle disabled={busy} label="Pause the whole API" on={!!s.frozen} onClick={() => void put({ frozen: !s.frozen })} /></div>
    <h4>Purposes</h4>
    {Object.entries(PURPOSE_WORDS).map(([k, l]) => <div className="frow" key={k}><div className="grow"><b>{l}</b><small>Off: keys cannot send for this purpose.</small></div>
      <Toggle disabled={busy} label={l} on={!!s.purposes?.[k]} onClick={() => void put({ purposes: { [k]: !s.purposes?.[k] } })} /></div>)}
    <h4>Account types</h4>
    {([['normal', 'Regular business accounts'], ['professional', 'Professional and organisation accounts']] as const).map(([k, l]) => <div className="frow" key={k}><div className="grow"><b>{l}</b><small>Off: these businesses cannot use the API.</small></div>
      <Toggle disabled={busy} label={l} on={!(s.plansOff || []).includes(k)} onClick={() => void put({ plansOff: (s.plansOff || []).includes(k) ? s.plansOff.filter(x => x !== k) : [...(s.plansOff || []), k] })} /></div>)}
    <h4>Limits and price</h4>
    {num('perKeyDay', 'Messages per key per day', 'The most; a business can set less for a key.')}
    {num('perMinute', 'Messages per business per minute', 'Stops bulk sending.')}
    {num('keysPerOrg', 'Keys per business', 'Live keys at one time.')}
    {num('slowReports', 'Reports before slow-down', 'Reports in one day that slow a business down; 0 is off.')}
    {num('slowPerMinute', 'Slowed messages per minute', 'The limit while slowed down.')}
    <div className="frow"><div className="grow"><b>Price model</b><small>Now: per message {price(s.msgPaise)}, per month {price(s.monthPaise)}.</small></div>
      <select aria-label="Price model" disabled={busy} value={s.priceModel} onChange={e => void put({ priceModel: e.target.value as BizApiSettings['priceModel'] })}>{MODELS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
    {num('msgPaise', 'Price per message (₹)', 'For example 0.35. Empty = not set.')}
    {num('monthPaise', 'Price per month (₹)', 'Empty = not set.')}
    {bad ? <p className="errbox" role="alert">{bad}</p> : null}
    <div className="row mt"><button className="btn sm" disabled={busy || !!bad} onClick={() => void run(async () => {
      if (!(await ask('Save the limits and prices? (kept in the history)'))) throw new Error('cancelled');
      await api('/admin/biz-api/settings', { method: 'PUT', body: { perKeyDay: Number(f.perKeyDay), perMinute: Number(f.perMinute), keysPerOrg: Number(f.keysPerOrg), slowReports: Number(f.slowReports), slowPerMinute: Number(f.slowPerMinute), msgPaise: toPaise(f.msgPaise), monthPaise: toPaise(f.monthPaise) } }); setEdit({});
    })}>Save limits and price</button></div>
    <h4>Templates to review ({v.data.templates.length})</h4>
    {v.data.templates.length ? <div className="tablewrap"><table className="tbl"><tbody>{v.data.templates.map(t => <tr key={t.id}><td><b>{t.name}</b> · {t.lang}<br /><small>{t.business} · {codeWord(t.kind)}</small></td><td>{t.text}</td>
      <td className="row"><button className="btn sm" disabled={busy} onClick={() => void run(() => api(`/admin/biz-api/templates/${t.id}`, { method: 'POST', body: { ok: true } }))}>Approve</button>
        <button className="btn sm ghost" disabled={busy} onClick={() => void run(async () => { const r = await ask(`Refuse "${t.name}"? The business sees the reason.`); if (!r || r.trim().length < 3) throw new Error('a reason of 3 letters or more is needed'); await api(`/admin/biz-api/templates/${t.id}`, { method: 'POST', body: { ok: false, reason: r.trim() } }); })}>Refuse</button></td></tr>)}</tbody></table></div> : <p className="muted">None waiting.</p>}
    <h4>Businesses with keys</h4>
    {v.data.businesses.length ? <Many ids={v.data.businesses.map(b => b.org)} name={id => v.data!.businesses.find(b => b.org === id)?.name ?? id} done={v.reload} acts={([[true, 'Switch on'], [false, 'Switch off']] as const).map(([on, n]) => ({ key: String(on), name: n, plain: true, no: (id: string) => v.data!.businesses.find(b => b.org === id)?.on === on ? 'Already so' : null, each: (id: string) => api(`/admin/biz-api/org/${id}`, { method: 'PUT', body: { on } }), undo: (id: string) => api(`/admin/biz-api/org/${id}`, { method: 'PUT', body: { on: !on } }) }))}>{pk => <div className="tablewrap"><table className="tbl"><tbody>{v.data!.businesses.map(b => <tr key={b.org}><Pick p={pk} id={b.org} name={b.name} /><td><b>{b.name}</b><br /><small>{b.keys} keys</small></td>
      <td><Toggle disabled={busy} label={`${b.name} may use the API`} on={b.on} onClick={() => void run(() => api(`/admin/biz-api/org/${b.org}`, { method: 'PUT', body: { on: !b.on } }))} /></td>
      <td><button className="btn sm danger" disabled={busy} onClick={() => void run(async () => { if (!(await ask(`Stop every key of ${b.name} now?`))) throw new Error('cancelled'); await api(`/admin/biz-api/org/${b.org}/kill`, { method: 'POST' }); })}>Kill all keys</button></td></tr>)}</tbody></table></div>}</Many> : <p className="muted">No business has a key yet.</p>}
    <Hooks />
    <h4>Reports from people ({v.data.reports.length})</h4>
    {v.data.reports.length ? <Many ids={v.data.reports.map(r => r.key)} name={id => v.data!.reports.find(r => r.key === id)?.name || id} done={v.reload} acts={[{ key: 'done', name: 'Done', plain: true, note: 'They leave this list for good.', each: id => api(`/admin/biz-api/reports/${encodeURIComponent(id)}`, { method: 'DELETE' }) }]}>{pk => <div className="tablewrap"><table className="tbl"><tbody>{v.data!.reports.map(r => <tr key={r.key}><Pick p={pk} id={r.key} name={r.name ?? r.key} /><td><b>{r.name}</b><br /><small>{r.at ? new Date(r.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : ''}</small></td><td>{r.reason}</td>
      <td><button className="btn sm ghost" disabled={busy} onClick={() => void run(() => api(`/admin/biz-api/reports/${encodeURIComponent(r.key)}`, { method: 'DELETE' }))}>Done</button></td></tr>)}</tbody></table></div>}</Many> : <p className="muted">No reports.</p>}
  </Card>;
}
