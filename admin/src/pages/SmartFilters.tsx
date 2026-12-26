/* R50 Smart Filters Management (owner, confirmed 2 Dec). Two parts:
   1. Switches: the master, one per collection (text, time, location, mood, weather, date, festival), the other ON/OFFs of the spec
      (animated text, multilingual, automatic time, automatic location, weather information, custom templates), and per mode
      (Hush / Glow) which collections show. All in the base config layer: versioned, kept in the history, with "Put back" in the history.
   2. Templates: create, edit (a new version, back to draft), preview, publish, disable, restore any kept version, delete; category,
      languages, font, animation, default style, plans. Every action needs a reason and is kept in the history by the server.
   Places and times are placeholders ({city}, {time}, …) the phone fills from what the person chose; the server refuses coordinates. */
import { Many, Pick, PickAll } from './BulkBar';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { api, useSettingsChanged } from '../api';
import { PhotoLooks, FilterPerson } from './StaffTools';
import { KIT } from '../App';
import { codeWord } from '../plainWords';

type Layer = Record<string, unknown>;
type Tpl = { id: string; type: string; name: string; category: string; text: Record<string, string>; style: Record<string, unknown>; plans: string[];
  animated: boolean; state: string; version: number; by: string; at: number; history: { version: number; what: string; by: string; at: number; reason: string }[] };
type List = { items: Tpl[]; types: string[]; langs: string[]; placeholders: string[]; fonts: string[]; animations: string[] };
const TYPE_KEY = (t: string) => 'sf' + t[0].toUpperCase() + t.slice(1);
const EXTRA: [string, string][] = [['sfAnimatedText', 'Animated text'], ['sfMultilingual', 'Multilingual text'], ['sfAutoTime', 'Automatic time'],
  ['sfAutoLocation', 'Automatic location (city only, the person chooses)'], ['sfWeatherInfo', 'Weather information (needs a connected source)'], ['sfCustomTemplates', 'Custom templates']];
const MODES = ['hush', 'glow'] as const;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const get = (o: unknown, path: string): unknown => path.split('.').reduce<unknown>((x, k) => (x && typeof x === 'object' ? (x as Record<string, unknown>)[k] : undefined), o);
function set(o: Layer, path: string, v: unknown): Layer {
  const [k, ...rest] = path.split('.'); const cur = (o[k] && typeof o[k] === 'object' ? o[k] : {}) as Layer;
  return { ...o, [k]: rest.length ? set(cur, rest.join('.'), v) : v };
}
const SAMPLE: Record<string, string> = { city: 'Madurai', district: 'Madurai', state: 'Tamil Nadu', time: '06:30 AM', date: '01 Dec', weekday: 'Monday', month: 'December', year: '2026', weather: 'Rainy', name: 'Name' };
const fill = (s: string) => s.replace(/\{([a-z]+)\}/gi, (_, k: string) => SAMPLE[k] ?? `{${k}}`);

export function SmartFilters() {
  const { Card, Pill, Toggle } = KIT;
  const [base, setBase] = useState<Layer | null>(null); const [list, setList] = useState<List | null>(null);
  const [err, setErr] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState(''); const [pick, setPick] = useState<string | null>(null); const [ftype, setFtype] = useState('');
  const [draft, setDraft] = useState({ type: 'time', name: '', category: '', en: '', other: '', otherLang: 'ta', font: 'NotoSans', size: 36, color: '#FFFFFF', animation: 'none', plans: '' });
  const load = useCallback(async () => {
    try { const l = await api<{ layers: Record<string, Layer> }>('/admin/config/layers'); setBase(l.layers.base ?? {}); setList(await api<List>('/admin/smart-filters/templates')); setErr(null); }
    catch (e) { setErr((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]); useSettingsChanged(load);
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(null); try { await f(); setMsg(done); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const saveBase = (next: Layer, done: string) => run(() => api('/admin/config/base', { method: 'PUT', body: next }), done);
  const ok = reason.trim().length >= 5;
  const cur = useMemo(() => list?.items.find(t => t.id === pick) ?? null, [list, pick]);
  if (!base || !list) return <Card title="Smart filters"><p className="muted">{err ?? 'Loading…'}</p></Card>;
  const on = (p: string) => get(base, p) === true;
  const master = on('features.smartFilters');

  const create = () => {
    const text: Record<string, string> = { en: draft.en }; if (draft.other.trim()) text[draft.otherLang] = draft.other;
    return run(() => api('/admin/smart-filters/templates', { method: 'POST', body: { type: draft.type, name: draft.name, category: draft.category, text,
      style: { font: draft.font, size: Number(draft.size), color: draft.color, animation: draft.animation }, animated: draft.animation !== 'none',
      plans: draft.plans.split(',').map(s => s.trim()).filter(Boolean) } }), 'Draft created');
  };
  // one literal path per action, so the API map test can read each call (no variable last piece)
  const call = (t: Tpl, a: 'publish' | 'disable' | 'restore', body: Record<string, unknown>) =>
    a === 'publish' ? api(`/admin/smart-filters/templates/${t.id}/publish`, { method: 'POST', body })
    : a === 'disable' ? api(`/admin/smart-filters/templates/${t.id}/disable`, { method: 'POST', body })
    : api(`/admin/smart-filters/templates/${t.id}/restore`, { method: 'POST', body });
  const act = (t: Tpl, a: 'publish' | 'disable' | 'restore', extra: Record<string, unknown> = {}) => run(() => call(t, a, { reason: reason.trim(), ...extra }), `${a}: ${t.name}`);

  return (
    <div className="grid">
      <Card title="Smart filters" extra={<Pill tone={master ? 'mint' : 'amber'}>{master ? 'ON' : 'OFF'}</Pill>}>
        <p className="muted">Text, time, location, mood, weather, date and festival overlays in the existing photo and video editor. A collection shows
          only while the master, the collection and that mode (Hush / Glow) are all on. Everything starts OFF. No paid AI or filter service is used.</p>
        <table className="tbl"><thead><tr><th>Switch</th><th>On</th>{MODES.map(m => <th key={m}>{m === 'hush' ? 'Hush' : 'Glow'}</th>)}</tr></thead><tbody>
          <tr><td><b>Master</b></td><td><Toggle on={master} disabled={busy} label="Smart filters master" onClick={() => saveBase(set(base, 'features.smartFilters', !master), `Master ${master ? 'OFF' : 'ON'}`)} /></td><td /><td /></tr>
          {list.types.map(t => <tr key={t}><td>{t === 'smartText' ? 'Smart text' : t[0].toUpperCase() + t.slice(1)}</td>
            <td><Toggle on={on(`features.${TYPE_KEY(t)}`)} disabled={busy} label={`${t} filters`} onClick={() => saveBase(set(base, `features.${TYPE_KEY(t)}`, !on(`features.${TYPE_KEY(t)}`)), `${t}: saved`)} /></td>
            {MODES.map(m => { const p = `defaults.${m}.smartFilters.${t}`; return <td key={m}><Toggle on={on(p)} disabled={busy} label={`${t} in ${m}`} onClick={() => saveBase(set(base, p, !on(p)), `${t} in ${m}: saved`)} /></td>; })}
          </tr>)}
          {EXTRA.map(([k, label]) => <tr key={k}><td>{label}</td><td><Toggle on={on(`features.${k}`)} disabled={busy} label={label} onClick={() => saveBase(set(base, `features.${k}`, !on(`features.${k}`)), `${label}: saved`)} /></td><td /><td /></tr>)}
        </tbody></table>
        <p className="muted small">These are settings for everyone: see and put back any change on All switches → history. Weather information stays off in the app until a real weather source is connected.</p>
      </Card>
      <Card title="New template (saved as a draft)">
        <div className="row">
          <select aria-label="Type" value={draft.type} onChange={e => setDraft({ ...draft, type: e.target.value })}>{list.types.map(t => <option key={t} value={t}>{codeWord(t)}</option>)}</select>
          <input aria-label="Name" placeholder="Name" value={draft.name} onChange={e => setDraft({ ...draft, name: e.target.value })} />
          <input aria-label="Category" placeholder="Category (e.g. Golden hour)" value={draft.category} onChange={e => setDraft({ ...draft, category: e.target.value })} />
        </div>
        <div className="row">
          <input aria-label="English text" placeholder="English text, e.g. GOLDEN HOUR · {time}" value={draft.en} onChange={e => setDraft({ ...draft, en: e.target.value })} style={{ minWidth: 280 }} />
          <select aria-label="Second language" value={draft.otherLang} onChange={e => setDraft({ ...draft, otherLang: e.target.value })}>{list.langs.filter(l => l !== 'en').map(l => <option key={l} value={l}>{codeWord(l)}</option>)}</select>
          <input aria-label="Second language text" placeholder="Same in that language (optional)" value={draft.other} onChange={e => setDraft({ ...draft, other: e.target.value })} />
        </div>
        <div className="row">
          <select aria-label="Font" value={draft.font} onChange={e => setDraft({ ...draft, font: e.target.value })}>{list.fonts.map(f => <option key={f} value={f}>{codeWord(f)}</option>)}</select>
          <input aria-label="Size" type="number" min={8} max={200} value={draft.size} onChange={e => setDraft({ ...draft, size: Number(e.target.value) })} style={{ width: 70 }} />
          <input aria-label="Colour" value={draft.color} onChange={e => setDraft({ ...draft, color: e.target.value })} style={{ width: 120 }} />
          <select aria-label="Animation" value={draft.animation} onChange={e => setDraft({ ...draft, animation: e.target.value })}>{list.animations.map(a => <option key={a} value={a}>{codeWord(a)}</option>)}</select>
          <input aria-label="Plans" placeholder="Plans (ids, comma separated; empty = everyone)" value={draft.plans} onChange={e => setDraft({ ...draft, plans: e.target.value })} />
        </div>
        <p className="muted small">Placeholders the phone fills: {list.placeholders.map(p => `{${p}}`).join(' ')}. Preview: {fill(draft.en) ? <b style={{ color: draft.color }}>{fill(draft.en)}</b> : '—'}</p>
        <button className="btn sm prism" disabled={busy || !draft.name || !draft.category || !draft.en} onClick={create}>Create draft</button>
      </Card>
      <Card title={`Templates · ${list.items.length}`}>
        <div className="row"><select aria-label="Filter by type" value={ftype} onChange={e => setFtype(e.target.value)}><option value="">All types</option>{list.types.map(t => <option key={t} value={t}>{codeWord(t)}</option>)}</select>
          <label className="small">Reason for publish / disable / restore / delete <input aria-label="Reason" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label></div>
        {msg ? <p className="muted">{msg}</p> : null}
        <Many ids={list.items.filter(t => !ftype || t.type === ftype).map(t => t.id)} name={id => list.items.find(t => t.id === id)?.name ?? id} done={() => void load()} acts={[
          ...([['publish', 'Publish'], ['disable', 'Disable']] as const).map(([k, n]) => ({ key: k, name: n, no: (id: string) => (list.items.find(t => t.id === id)?.state === 'published') === (k === 'publish') ? 'Already so' : null, each: (id: string, why: string) => api(`/admin/smart-filters/templates/${id}/${k}`, { method: 'POST', body: { reason: why } }) })),
          { key: 'del', name: 'Delete', danger: true, each: (id, why) => api(`/admin/smart-filters/templates/${id}`, { method: 'DELETE', body: { reason: why } }) }]}>{pk => <table className="tbl"><thead><tr><PickAll p={pk} /><th>Name</th><th>Type</th><th>Category</th><th>Languages</th><th>State</th><th>v</th><th></th></tr></thead>
          <tbody>{list.items.filter(t => !ftype || t.type === ftype).map(t => <tr key={t.id}><Pick p={pk} id={t.id} name={t.name} />
            <td><button className="btn sm ghost" onClick={() => setPick(t.id)}>{t.name}</button></td><td>{codeWord(t.type)}</td><td>{codeWord(t.category)}</td><td>{Object.keys(t.text).join(', ')}</td>
            <td><Pill tone={t.state === 'published' ? 'mint' : t.state === 'disabled' ? 'gray' : 'amber'}>{t.state}</Pill></td><td>{t.version}</td>
            <td className="row">
              {t.state !== 'published' ? <button className="btn sm ghost" disabled={busy || !ok} onClick={() => act(t, 'publish')}>Publish</button> : <button className="btn sm ghost" disabled={busy || !ok} onClick={() => act(t, 'disable')}>Disable</button>}
              <button className="btn sm ghost" disabled={busy || !ok} onClick={() => run(() => api(`/admin/smart-filters/templates/${t.id}`, { method: 'DELETE', body: { reason: reason.trim() } }), 'Deleted')}>Delete</button>
            </td></tr>)}</tbody></table>}</Many>
      </Card>
      {cur ? <Card title={`${cur.name} · preview and history`}>
        <div style={{ padding: 24, borderRadius: 12, background: '#1b1530', textAlign: 'center' }}>
          {Object.entries(cur.text).map(([l, s]) => <div key={l} style={{ color: String(cur.style.color ?? '#fff'), fontSize: Math.min(Number(cur.style.size ?? 32), 48), fontWeight: 700 }}>{fill(s)}</div>)}
        </div>
        <p className="muted small">Font {String(cur.style.font ?? 'NotoSans')} · animation {String(cur.style.animation ?? 'none')} · plans {cur.plans.length ? cur.plans.join(', ') : 'everyone'} · last change {cur.by}, {when(cur.at)} (IST)</p>
        <table className="tbl"><thead><tr><th>Version</th><th>What</th><th>Who</th><th>When (IST)</th><th>Why</th><th></th></tr></thead>
          <tbody>{cur.history.map(h => <tr key={`${h.version}-${h.at}`}><td>v{h.version}</td><td>{h.what}</td><td>{h.by}</td><td>{when(h.at)}</td><td className="small">{h.reason}</td>
            <td>{h.version !== cur.version ? <button className="btn sm ghost" disabled={busy || !ok} onClick={() => act(cur, 'restore', { version: h.version })}>Restore as draft</button> : null}</td></tr>)}</tbody></table>
      </Card> : null}
      <PhotoLooks />
      <FilterPerson />
    </div>
  );
}
