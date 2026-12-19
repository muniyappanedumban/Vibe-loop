// Small-shop ads in Ads Desk (owner 14 Dec; contract v1, section 6): the ten switches (all OFF), where shops may make ads, the limits,
// and the price of each time slot. Everything is kept by the server (/admin/ads/policy, keys shop and slots); a slot price change waits for a second person.
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, ApprovalPending } from '../api';
import { ask } from '../Ask';
import { SWITCHES, LIMITS, MAX_SLOTS, percentOf, bpsOf, priceWords, slotsProblem, daysText, daysOf, type Shop, type Slot } from '../shopAds';

type Policy = { shop?: Shop; slots?: Slot[] };
const reasonFor = async (what: string) => { const r = await ask(`${what}\nWhy? (kept in the history)`); return r && r.trim().length >= 5 ? r.trim() : null; };

export function ShopAds() {
  const { Card, Toggle, Pill } = KIT; const pol = useApi<Policy>('/admin/ads/policy'); const center = useApi<{ items: { id: string; switchOn: boolean }[] }>('/admin/features/center');
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [lim, setLim] = useState<Partial<Record<string, string>>>({}); const [rows, setRows] = useState<Slot[] | null>(null); const [pct, setPct] = useState<Record<string, string>>({}); const [dayTxt, setDayTxt] = useState<Record<number, string>>({});
  const on = (k: string) => center.data?.items.find(i => i.id === k)?.switchOn === true; const known = (k: string) => !!center.data?.items.some(i => i.id === k);
  const run = async (f: () => Promise<unknown>, done: string, after?: () => void) => { setBusy(true); setMsg(null);
    try { await f(); setMsg(done); after?.(); } catch (e) { setMsg(e instanceof ApprovalPending ? e.message : `Not saved: ${(e as Error).message}`); if (e instanceof ApprovalPending) after?.(); } finally { setBusy(false); } };
  const flip = async (k: string, name: string) => { const to = !on(k); const reason = await noted(`Turn "${name}" ${to ? 'on' : 'off'}?`); if (!reason) { setMsg('Nothing changed: a reason of 5 letters or more is needed.'); return; }
    void run(() => api(`/admin/features/center/${k}/switch`, { method: 'PUT', body: { on: to, reason } }), 'Saved successfully.', center.reload); };
  const shop = pol.data?.shop; const slots = rows ?? pol.data?.slots ?? [];
  const patch: Record<string, number> = {}; let limBad: string | null = null;
  if (shop) for (const [k, label, lo, hi] of LIMITS) { const raw = lim[k]; if (raw === undefined || raw.trim() === '' || Number(raw) === shop[k]) continue; const n = Number(raw);
    if (!Number.isInteger(n) || n < lo || n > hi) limBad = `${label}: a whole number from ${lo} to ${hi}.`; else patch[k] = n; }
  const upd = (i: number, p: Partial<Slot>) => setRows(slots.map((s, j) => j === i ? { ...s, ...p } : s));
  const bad = slotsProblem(slots, shop?.minSlotMinutes ?? 30) ?? (Object.values(pct).some(v => bpsOf(v) === null) ? 'A price is a number from 10 to 1000 (100 = the normal price).' : Object.values(dayTxt).some(v => daysOf(v) === null) ? 'Other price on some days: write it as “sat 150, sun 150”, with mon tue wed thu fri sat sun and a number from 10 to 1000.' : null);
  const saveSlots = async () => { const reason = await reasonFor('Save the time slots and their prices? A second person must approve it. An ad already approved keeps the price it was approved at.'); if (!reason) { setMsg('Nothing changed: a reason of 5 letters or more is needed.'); return; }
    void run(() => api('/admin/ads/policy', { method: 'PUT', body: { slots, reason } }), 'Saved successfully.', () => { setRows(null); setPct({}); setDayTxt({}); pol.reload(); }); };
  return <Card title="Small-shop ads" extra={<Pill tone={SWITCHES.some(([k]) => on(k)) ? 'mint' : 'gray'}>{SWITCHES.filter(([k]) => on(k)).length} of {SWITCHES.length} on</Pill>}>
    <p className="muted">Easy ads for a small shop: near the shop, at the times it chooses, with a hold button. Every part starts switched off. Switching a part off never widens an ad that is already approved.</p>
    {msg ? <p className="note" role="status"><b>{msg}</b></p> : null}
    <h4>Parts</h4>
    {center.error ? <p className="muted">The switches could not be read: {center.error}</p> : !center.data ? <p className="muted">Loading…</p> : SWITCHES.map(([k, name, line]) => <div key={k} className="frow"><div className="grow"><b>{name}</b><small>{line}</small>
      {!known(k) ? <small>Not in this server build yet.</small> : k === 'adsSlotPrices' && on(k) && !on('adsSlots') ? <small>Does nothing until Time slots is on.</small> : null}</div>
      <Toggle disabled={busy || !known(k)} label={name} on={on(k)} onClick={() => void flip(k, name)} /></div>)}
    {pol.error ? <p className="muted">The ad settings could not be read: {pol.error}</p> : !pol.data ? <p className="muted">Loading…</p> : !shop ? <p className="note">The limits and time slots appear here when the server part of small-shop ads is in this build.</p> : <>
      <h4>Where shops can make these ads</h4>
      {([['app', 'In the app'], ['web', 'On the Ads Manager website']] as const).map(([k, label]) => <div key={k} className="frow"><div className="grow"><b>{label}</b></div>
        <Toggle disabled={busy} label={label} on={shop[k]} onClick={async () => { const reason = await noted(`Turn small-shop ads ${shop[k] ? 'off' : 'on'}: ${label.toLowerCase()}?`); if (reason) void run(() => api('/admin/ads/policy', { method: 'PUT', body: { shop: { [k]: !shop[k] }, reason } }), 'Saved successfully.', pol.reload); }} /></div>)}
      <h4>Limits</h4>
      {LIMITS.map(([k, label, lo, hi]) => <div key={k} className="frow"><div className="grow"><b>{label}</b><small>From {lo.toLocaleString('en-IN')} to {hi.toLocaleString('en-IN')}. Now {shop[k]?.toLocaleString('en-IN') ?? 'not set'}.</small></div>
        <input aria-label={label} inputMode="numeric" maxLength={6} style={{ width: 110 }} value={lim[k] ?? String(shop[k])} onChange={e => setLim({ ...lim, [k]: e.target.value })} /></div>)}
      {limBad ? <p className="errbox" role="alert">{limBad}</p> : null}
      <div className="row mt"><button className="btn sm" disabled={busy || !!limBad || !Object.keys(patch).length} onClick={async () => { const reason = await noted('Save the limits'); if (reason) void run(() => api('/admin/ads/policy', { method: 'PUT', body: { shop: patch, reason } }), 'Saved successfully.', () => { setLim({}); pol.reload(); }); }}>Review and save</button></div>
      <h4>Time slots and prices</h4>
      <p className="muted small">Times are India time. A slot that ends before it starts runs past midnight. Price: 100 is the normal price, 120 is 20 % more, 80 is 20 % less. Place and spot prices multiply with it.{on('adsSlotPrices') ? '' : ' Shops pay the same price all day until “Price by time slot” is on.'}</p>
      {slots.length ? <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Name</th><th>Short name</th><th>From</th><th>To</th><th>Price, % of normal</th><th>Other price on some days</th><th>Shown to shops</th><th /></tr></thead><tbody>{slots.map((s, i) => <tr key={i}>
        <td><input aria-label={`Slot ${i + 1}: name`} maxLength={30} value={s.name} onChange={e => upd(i, { name: e.target.value })} style={{ width: 110 }} /></td>
        <td><input aria-label={`Slot ${i + 1}: short name`} maxLength={20} value={s.id} onChange={e => upd(i, { id: e.target.value.trim().toLowerCase() })} style={{ width: 80 }} /></td>
        <td><input aria-label={`Slot ${i + 1}: from`} type="time" value={s.from} onChange={e => upd(i, { from: e.target.value })} /></td>
        <td><input aria-label={`Slot ${i + 1}: to`} type="time" value={s.to} onChange={e => upd(i, { to: e.target.value })} /></td>
        <td><input aria-label={`Slot ${i + 1}: price, % of normal`} inputMode="decimal" maxLength={6} style={{ width: 64 }} value={pct[i] ?? percentOf(s.bps)} onChange={e => { setPct({ ...pct, [i]: e.target.value }); const b = bpsOf(e.target.value); if (b !== null) upd(i, { bps: b }); }} /> <span className="muted small">{priceWords(s.bps)}</span></td>
        <td><input aria-label={`Slot ${i + 1}: other price on some days`} placeholder="sat 150, sun 150" maxLength={80} style={{ width: 150 }} value={dayTxt[i] ?? daysText(s.dayBps)} onChange={e => { setDayTxt({ ...dayTxt, [i]: e.target.value }); const d = daysOf(e.target.value); if (d) { const { dayBps: _old, ...rest } = s; setRows(slots.map((x, j) => j === i ? (Object.keys(d).length ? { ...rest, dayBps: d } : rest) : x)); } }} /></td>
        <td><Toggle disabled={busy} label={`${s.name || 'Slot'}: shown to shops`} on={s.on} onClick={() => upd(i, { on: !s.on })} /></td>
        <td><button className="btn sm ghost" disabled={busy} onClick={() => { setRows(slots.filter((_, j) => j !== i)); setPct({}); setDayTxt({}); }}>Remove</button></td></tr>)}</tbody></table></div> : <p className="muted">No time slot yet.</p>}
      {rows && bad ? <p className="errbox" role="alert">{bad}</p> : null}
      <div className="row mt wrap"><button className="btn sm ghost" disabled={busy || slots.length >= MAX_SLOTS} onClick={() => setRows([...slots, { id: '', name: '', from: '09:00', to: '12:00', on: false, bps: 10000 }])}>Add a time slot</button>
        <button className="btn sm" disabled={busy || !rows || !!bad} onClick={() => void saveSlots()}>Review and save</button>{rows ? <button className="btn sm ghost" disabled={busy} onClick={() => { setRows(null); setPct({}); setDayTxt({}); }}>Undo my changes</button> : null}</div></>}
  </Card>;
}
