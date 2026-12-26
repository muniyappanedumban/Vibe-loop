// Rules, names, icons and open hours of every module and section (owner 20 Dec; server module_rules.py, switch moduleRules OFF). On the Simple app page.
import { noted } from '../noted';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';

type L = { en: string; ta: string; hi: string };
type H = { days: number[]; from: string; to: string };
export type RuleItem = { name: L; icon: string; rules: L; mustRead: boolean; mandatory: boolean; hours: H[]; prices: string[]; v?: number };
const EMPTY = (): RuleItem => ({ name: { en: '', ta: '', hi: '' }, icon: '', rules: { en: '', ta: '', hi: '' }, mustRead: false, mandatory: false, hours: [], prices: [] });
const LANG: [keyof L, string][] = [['en', 'English'], ['ta', 'Tamil'], ['hi', 'Hindi']];
export const keyOk = (k: string) => /^[A-Za-z][A-Za-z0-9_]{0,40}(\.[A-Za-z0-9_-]{1,64})?$/.test(k);
export const hoursText = (h: H[]) => h.map(x => `${x.from}-${x.to}`).join(', ');
export const hoursOf = (s: string): H[] | null => { const out: H[] = []; for (const p of s.split(',').map(x => x.trim()).filter(Boolean)) { const m = /^(\d\d:\d\d)-(\d\d:\d\d)$/.exec(p); if (!m) return null; out.push({ days: [0, 1, 2, 3, 4, 5, 6], from: m[1], to: m[2] }); } return out; };
const strip = (x: Record<string, RuleItem>) => Object.fromEntries(Object.entries(x).map(([k, v]) => { const { v: _v, ...r } = v; return [k, r]; }));

export function ModuleRules() {
  const { Card } = KIT; const q = useApi<{ items: Record<string, RuleItem> }>('/admin/module-rules');
  const [now, setNow] = useState<Record<string, RuleItem> | null>(null), [open, setOpen] = useState(''), [add, setAdd] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState<string | null>(null), [hrs, setHrs] = useState('');
  useEffect(() => { if (q.data) setNow(q.data.items); }, [q.data]);
  if (q.error) return <Card title="Rules, names and hours"><Off r={q} /></Card>;
  if (!q.data || !now) return <Card title="Rules, names and hours"><p className="muted">Loading…</p></Card>;
  const set = (k: string, f: (x: RuleItem) => RuleItem) => setNow(n => ({ ...n!, [k]: f(n![k]) }));
  const it = open ? now[open] : null;
  const save = async () => {
    const reason = await noted('Save the rules, names and hours.\nWhy? (5 characters or more; kept in the activity record)');
    if (reason === null || reason.trim().length < 5) { setMsg('Not saved: write a reason of 5 characters or more.'); return; }
    setBusy(true);
    try { await api('/admin/module-rules', { method: 'PUT', body: { items: strip(now), was: q.data!.items, reason: reason.trim() } }); setMsg('Saved successfully. Open apps take it on their next screen.'); q.reload(); }
    catch (e) { setMsg(`Not saved: ${(e as Error).message}`); q.reload(); } finally { setBusy(false); }
  };
  return <Card title="Rules, names and hours">
    <p className="muted">For a module (shop, lift, hush, glow, food, parcel, travel, home, ads) or a section (Screen.section, the same ids as Sections). Names and rules in English, Tamil and Hindi; an icon name from the app's icon set; open hours in India time (none = always open; safety sections are never closed). Prices come from the price book codes, read only.</p> <SwitchHere k={'moduleRules'} />
    {msg ? <p className="muted" role="status">{msg}</p> : null}
    <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>{Object.keys(now).sort().map(k => <button key={k} className={'btn sm' + (k === open ? '' : ' ghost')} onClick={() => { setOpen(k); setHrs(hoursText(now[k].hours)); }}>{now[k].name.en || k}</button>)}</div>
    <div className="row" style={{ gap: 8, marginTop: 8 }}><input aria-label="New module or section" placeholder="shop or ShopHome.near" value={add} onChange={e => setAdd(e.target.value.trim())} />
      <button className="btn sm" disabled={!keyOk(add) || !!now[add]} onClick={() => { setNow({ ...now, [add]: EMPTY() }); setOpen(add); setHrs(''); setAdd(''); }}>Add</button></div>
    {it ? <div style={{ marginTop: 12 }}><h3>{open}</h3>
      {LANG.map(([l, n]) => <label key={'n' + l} style={{ display: 'block' }}>Name ({n}) <input maxLength={40} value={it.name[l]} onChange={e => set(open, x => ({ ...x, name: { ...x.name, [l]: e.target.value } }))} /></label>)}
      <label style={{ display: 'block' }}>Icon <input maxLength={30} value={it.icon} onChange={e => set(open, x => ({ ...x, icon: e.target.value.trim() }))} /></label>
      {LANG.map(([l, n]) => <label key={'r' + l} style={{ display: 'block' }}>Rules and instructions ({n})<textarea rows={4} maxLength={4000} style={{ width: '100%' }} value={it.rules[l]} onChange={e => set(open, x => ({ ...x, rules: { ...x.rules, [l]: e.target.value } }))} /></label>)}
      <label><input type="checkbox" checked={it.mustRead} onChange={e => set(open, x => ({ ...x, mustRead: e.target.checked }))} /> Must read before use</label>{' '}
      <label><input type="checkbox" checked={it.mandatory} onChange={e => set(open, x => ({ ...x, mandatory: e.target.checked }))} /> Mandatory (a person can't switch it off)</label>
      <label style={{ display: 'block' }}>Open hours, e.g. 09:00-13:00, 16:00-21:00 <input value={hrs} onChange={e => { setHrs(e.target.value); const h = hoursOf(e.target.value); if (h) set(open, x => ({ ...x, hours: h })); }} />{hoursOf(hrs) ? null : <span className="muted"> not valid yet</span>}</label>
      <label style={{ display: 'block' }}>Price book codes or lift:bike, lift:auto, lift:car, lift:way, lift:parcel (comma separated) <input value={it.prices.join(', ')} onChange={e => set(open, x => ({ ...x, prices: e.target.value.split(',').map(s => s.trim()).filter(Boolean).slice(0, 12) }))} /></label>
      <button className="btn sm ghost" onClick={() => { const { [open]: _gone, ...rest } = now; setNow(rest); setOpen(''); }}>Remove {open}</button></div> : null}
    <div className="row" style={{ gap: 8, marginTop: 12 }}><button className="btn" disabled={busy || JSON.stringify(now) === JSON.stringify(q.data.items)} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
      <button className="btn ghost" disabled={busy || JSON.stringify(now) === JSON.stringify(q.data.items)} onClick={() => { setNow(q.data!.items); setMsg(null); }}>Undo changes</button></div>
  </Card>;
}
