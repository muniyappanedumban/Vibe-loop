/* My Style: which parts of the page show, and your staff's words by season, kind of place and state. GET/PUT /admin/style. The switch and the free and paid rules are on the same page. */
import { useState } from 'react';
import { KIT } from '../App';
import { Quiet } from '../TurnOn';
import { api, useApi } from '../api';

type Row = Record<string, string>; type Group = Record<string, Row>;
type View = { parts: Record<string, boolean>; seasons: Group; places: Group; months: Record<string, string>; local: Group; weekly: { on: boolean; day: number; hour: number }; states: { code: string; name: string }[] };
const PARTS: Record<string, string> = { photo: 'Read the photo on the phone', recolour: 'Try new colours on the photo', sizes: 'Height, weight and sizes', hair: 'Hair, beard and glasses', week: 'Dress plan for the week', season: 'Season, place and safety', local: 'Local dress of the state' };
const LABEL: Row = { name: 'Name', wear: 'Clothes', shoes: 'Shoes', carry: 'Carry', watch: 'Watch', safety: 'Safety', men: 'Men', women: 'Women' }; const ORDER = ['name', 'wear', 'shoes', 'watch', 'carry', 'safety', 'men', 'women'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export function StyleTexts() {
  const { Card, Toggle } = KIT; const r = useApi<View>('/admin/style'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [pick, setPick] = useState('seasons.hot'); const [draft, setDraft] = useState<Row | null>(null); const [st, setSt] = useState('IN'); const [mon, setMon] = useState<string | null>(null); const [loc, setLoc] = useState<Row | null>(null);
  if (!r.data) return <Quiet r={r} title="My Style: parts and words" />; const v = r.data, [g, k] = pick.split('.') as ['seasons' | 'places', string]; const row = draft ?? v[g][k]; const local = v.local[st] ?? { men: '', women: '' }; const [own, months] = [mon ?? v.months[st] ?? v.months.IN, v.months[st] !== undefined];
  const save = async (body: object) => { setBusy(true); setMsg(''); try { await api('/admin/style', { method: 'PUT', body }); setMsg('Saved successfully.'); setDraft(null); setLoc(null); setMon(null); r.reload(); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); } setBusy(false); };
  return <Card title="My Style: parts and words">
    {msg && <p className="note" role="status">{msg}</p>}
    <table><tbody>{Object.entries(PARTS).map(([p, n]) => <tr key={p}><td>{n}</td><td style={{ textAlign: 'right' }}><Toggle label={n} on={v.parts[p]} disabled={busy} onClick={() => save({ parts: { [p]: !v.parts[p] } })} /></td></tr>)}</tbody></table>
    <p className="note mt">A phone notice once a week that a new dress plan is ready, only for people who ask for it.</p>
    <div className="row"><Toggle label="Weekly notice" on={v.weekly.on} disabled={busy} onClick={() => save({ weekly: { ...v.weekly, on: !v.weekly.on } })} />
      <select aria-label="Day of the weekly notice" value={v.weekly.day} disabled={busy} onChange={e => save({ weekly: { ...v.weekly, day: Number(e.target.value) } })}>{['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((n, i) => <option key={n} value={i}>{n}</option>)}</select>
      <select aria-label="Hour of the weekly notice" value={v.weekly.hour} disabled={busy} onChange={e => save({ weekly: { ...v.weekly, hour: Number(e.target.value) } })}>{Array.from({ length: 16 }, (_, i) => i + 6).map(h => <option key={h} value={h}>{`${h % 12 || 12} ${h < 12 ? 'am' : 'pm'}`}</option>)}</select></div>
    <p className="note mt">Words by season and place. People see them as they are written here.</p>
    <select aria-label="Season or place" value={pick} disabled={busy} onChange={e => { setPick(e.target.value); setDraft(null); }}><optgroup label="Season">{Object.entries(v.seasons).map(([c, x]) => <option key={c} value={`seasons.${c}`}>{x.name}</option>)}</optgroup><optgroup label="Place">{Object.entries(v.places).map(([c, x]) => <option key={c} value={`places.${c}`}>{x.name}</option>)}</optgroup></select>
    {ORDER.filter(f => f in row).map(f => <label key={f} style={{ display: 'flex', flexDirection: 'column', gap: 4, marginTop: 8 }}><span>{LABEL[f]}</span><input maxLength={f === 'name' ? 30 : 220} value={row[f]} disabled={busy} onChange={e => setDraft({ ...row, [f]: e.target.value })} /></label>)}
    <div className="row mt"><button className="btn sm prism" disabled={busy || !draft || draft.name.trim().length < 2} onClick={() => save({ [g]: { [k]: draft } })}>Save these words</button></div>
    <p className="note mt">By state: the season of each month, and the local dress.</p>
    <select aria-label="State" value={st} disabled={busy} onChange={e => { setSt(e.target.value); setLoc(null); setMon(null); }}>{v.states.map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select>
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill,minmax(112px,1fr))', gap: 8, marginTop: 8 }}>{MONTHS.map((m, i) => <label key={m} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}><span>{m}</span><select value={own[i]} disabled={busy} onChange={e => setMon(own.slice(0, i) + e.target.value + own.slice(i + 1))}>{[['h', 'hot'], ['r', 'rainy'], ['c', 'cold'], ['m', 'mild']].map(([c, s]) => <option key={c} value={c}>{v.seasons[s].name}</option>)}</select></label>)}</div>
    {!months ? <p className="note">This state follows All India until you save it.</p> : null}
    {st !== 'IN' ? (['men', 'women'] as const).map(f => <label key={f} style={{ display: 'flex', flexDirection: 'column', gap: 4, marginTop: 8 }}><span>Local dress, {f}</span><input maxLength={220} value={(loc ?? local)[f]} disabled={busy} onChange={e => setLoc({ ...(loc ?? local), [f]: e.target.value })} /></label>) : null}
    <div className="row mt"><button className="btn sm prism" disabled={busy || (!mon && !loc)} onClick={() => save({ ...(mon ? { months: { [st]: mon } } : {}), ...(loc ? { local: { [st]: loc } } : {}) })}>Save this state</button></div>
  </Card>;
}
