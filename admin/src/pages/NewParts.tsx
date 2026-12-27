import { sure } from '../Ask';
// The new parts people asked for (owner, 16 Dec): one card with every switch, who may use each, one person, limits, and one stop for all of them.
// It changes the same switches as the Switch desk; nothing is stored here.
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, ApprovalPending, useApi } from '../api';
import { Off } from '../TurnOn';
import { reasonOk } from '../simplePlaces';
import { GROUPS, NEW_PARTS, PHONES, onNow, ruleOf, waitsFor, whoLine, whoOf, whoProblem, type Row, type Rule, type Who } from '../newParts';
import { codeWord } from '../plainWords';

/** Plan, age, kind of account, phone, zone and city for one part. The server keeps the rule, and refuses it if somebody changed it meanwhile. */
export function WhoForm({ row, busy, save, close }: { row: Row; busy: boolean; save: (rule: Rule, was: Rule) => void; close: () => void }) {
  const plans = useApi<{ id: string; name: string }[]>('/admin/money/plans'); const zones = useApi<Record<string, { name: string }>>('/admin/zones'); const [w, setW] = useState<Who | null>(null); const was = row.rule ?? {}; const names = Array.isArray(plans.data) ? plans.data : [];
  const now = w ?? whoOf(was, names.map(p => p.id)); const full = { ...now, plans: { ...whoOf(was, names.map(p => p.id)).plans, ...now.plans } }; const bad = whoProblem(full);
  const box = (k: string, l: string, on: boolean, set: (v: boolean) => void) => <label key={k} style={{ display: 'inline-flex', gap: 6, alignItems: 'center', marginRight: 16, minHeight: 32 }}><input type="checkbox" checked={on} disabled={busy} onChange={e => set(e.target.checked)} />{l}</label>;
  return <div style={{ padding: '8px 0 14px' }}>
    <p className="muted small">Untick who should not have it. Everything ticked means everyone.</p>
    <p><b>Accounts</b><br />{GROUPS.map(([k, l]) => box(k, l, full.groups[k], v => setW({ ...full, groups: { ...full.groups, [k]: v } })))}{box('ver', 'Only verified accounts', full.verifiedOnly, v => setW({ ...full, verifiedOnly: v }))}</p>
    {names.length ? <p><b>Plans</b><br />{names.map(p => box(p.id, p.name, full.plans[p.id] !== false, v => setW({ ...full, plans: { ...full.plans, [p.id]: v } })))}</p> : null}
    <p><b>Phones and web</b><br />{PHONES.map(([k, l]) => box(k, l, full.phones[k], v => setW({ ...full, phones: { ...full.phones, [k]: v } })))}</p>
    <p><label>Youngest age <input type="number" min={13} max={99} value={full.minAge} disabled={busy} placeholder="Any" style={{ width: 90 }} onChange={e => setW({ ...full, minAge: e.target.value })} /></label></p>
    {zones.data && Object.keys(zones.data).length ? <p><b>Only in these zones</b> <span className="muted small">(none ticked: all of India. A zone holds its states.)</span><br />{Object.entries(zones.data).map(([id, z]) => box(id, z.name, full.regions.includes(id), v => setW({ ...full, regions: v ? [...full.regions, id] : full.regions.filter(x => x !== id) })))}</p> : null}
    <p><label>Only in these cities <input value={full.cities} disabled={busy} placeholder="All, or: chennai, madurai" style={{ minWidth: 260 }} onChange={e => setW({ ...full, cities: e.target.value })} /></label></p>
    {bad ? <p role="alert">{bad}</p> : null}
    <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}><button className="btn" disabled={busy || !w || !!bad} onClick={() => save(ruleOf(full, was), was)}>Save</button><button className="btn ghost" disabled={busy} onClick={close}>Close</button><a className="btn ghost" href={`#/switchdesk?q=${row.id}`}>States, districts and more</a></div></div>;
}

export function NewPartsCard() {
  const { Card } = KIT; const q = useApi<{ items: Row[] }>('/admin/features/center'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null); const [open, setOpen] = useState<string | null>(null);
  const rows = q.data?.items ?? []; const live = onNow(rows);
  const save = async (what: string, run: (reason: string) => Promise<unknown>) => {
    const reason = await noted(`${what}\nWhy? (5 characters or more; kept in the activity record)`);
    if (reason === null) { setMsg('Cancelled: nothing was changed.'); return; }
    if (!reasonOk(reason)) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true); try { await run(reason.trim()); setMsg('Saved successfully.'); } catch (e) { setMsg(e instanceof ApprovalPending ? 'Waiting for a second person to approve it.' : `Not saved: ${(e as Error).message}`); } finally { q.reload(); setBusy(false); }
  };
  const put = (k: string, on: boolean, reason: string) => api(`/admin/features/center/${k}/switch`, { method: 'PUT', body: { on, reason } });
  const stop = async () => { if (!await sure(`Turn off all ${live.length} new features that are on, for everyone?`)) return; await save(`Turn off all ${live.length} new features that are on, for everyone.`, async reason => { for (const k of live) await put(k, false, reason); }); };
  return <Card title="New features">
    <p className="muted">Each starts off. When one is on, a person can still switch it off for themselves. Nothing people made is deleted when you turn one off.</p>
    {msg ? <p role="status" className="small">{msg}</p> : null}
    {q.error ? <Off r={q} /> : !q.data ? <p className="muted">Loading…</p> : <>
      <table className="tbl newparts"><tbody>{NEW_PARTS.map(([group, keys]) => [<tr key={group}><th colSpan={3} scope="colgroup" style={{ textAlign: 'left' }}>{group}</th></tr>, ...keys.map(k => { const r = rows.find(x => x.id === k); if (!r) return null; const wait = r.switchOn ? waitsFor(k, rows) : null; const name = r.name ?? k;
        return [<tr key={k}><td><b>{name}</b><br /><span className="muted small">{codeWord(r.purpose)}{wait ? ` Waiting for: ${wait}.` : ''}</span></td>
          <td><button className="btn sm ghost" aria-expanded={open === k} aria-label={`Who may use ${name}: ${whoLine(r.rule)}`} onClick={() => setOpen(open === k ? null : k)}>{whoLine(r.rule)}</button></td>
          <td><button className={r.switchOn ? 'btn' : 'btn ghost'} role="switch" aria-checked={r.switchOn} aria-label={name} disabled={busy} onClick={() => save(`Turn ${r.switchOn ? 'off' : 'on'}: ${name}.`, reason => put(k, !r.switchOn, reason))}>{r.switchOn ? 'On' : 'Off'}</button></td></tr>, open === k ? <tr key={k + '-who'}><td colSpan={3}><WhoForm row={r} busy={busy} close={() => setOpen(null)} save={(rule, was) => save(`Who may use ${name}: ${whoLine(rule)}.`, reason => api(`/admin/features/center/${k}`, { method: 'PUT', body: { rule, was, reason } }))} /></td></tr> : null]; })])}</tbody></table>
      <div className="row" style={{ gap: 8, marginTop: 12, flexWrap: 'wrap' }}><button className="btn danger" disabled={busy || !live.length} onClick={stop}>Stop all of them now</button>
        <a className="btn ghost" href="#/accessdesk">One person</a><a className="btn ghost" href="#/userapp">Limits</a></div></>}
  </Card>;
}
