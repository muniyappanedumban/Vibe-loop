/* Owner 12 Dec (#35): per state. Languages first in the list (features.placeLanguages) and a creator share (features.placePayouts), both OFF.
   A state with nothing set follows all India. GET/PUT /admin/places/languages, /admin/places/payout-shares. Every change is kept in the history. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { TurnOn } from '../TurnOn';

type LangRow = { state: string; languages: string[]; changed: boolean; by?: string; reason?: string };
type ShareRow = { state: string; creatorShareBps: number; by?: string; reason?: string };
const tongue = new Intl.DisplayNames(['en'], { type: 'language' });
const lang = (c: string) => { try { return tongue.of(c) ?? c; } catch { return c; } };
/** Staff choose a state by its name; the server gets its two letters. */
function useStates() { const g = useApi<{ code: string; name: string }[]>('/geo/states'); return { all: g.data ?? [], name: (c: string) => g.data?.find(x => x.code === c)?.name ?? c }; }
const StateBox = ({ v, set, all }: { v: string; set: (c: string) => void; all: { code: string; name: string }[] }) => <select aria-label="State" value={v} onChange={e => set(e.target.value)}><option value="">Choose a state</option>{all.map(x => <option key={x.code} value={x.code}>{x.name}</option>)}</select>;

export function PlaceLanguages() {
  const { Card, Gate } = KIT; const r = useApi<{ on: boolean; known: string[]; states: LangRow[] }>('/admin/places/languages'); const g = useStates();
  const [st, setSt] = useState(''); const [langs, setLangs] = useState<string[]>([]); const pick = (s: string) => { setSt(s); setLangs(r.data?.states.find(x => x.state === s)?.languages ?? []); }; const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const save = async () => { setBusy(true); setErr(''); try { await api('/admin/places/languages', { method: 'PUT', body: { state: st, languages: langs, reason: why.trim() } }); setWhy(''); r.reload(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Languages by state"><Gate rs={[r]}>{() => <>
    {r.data!.on ? null : <TurnOn k="placeLanguages" title="Languages by state" then={r.reload} />}<p className="small muted">These languages come first in a person’s language list. No language is hidden. A state not listed follows all India.</p>
    <table className="wide"><thead><tr><th>State</th><th>Languages first</th><th>Changed by</th></tr></thead><tbody>
      {r.data!.states.map(x => <tr key={x.state}><td><button className="btn sm ghost" onClick={() => pick(x.state)}>{g.name(x.state)}</button></td><td>{x.languages.map(lang).join(', ') || 'None'}</td><td className="small muted">{x.changed ? `${x.by}: ${x.reason}` : 'Default'}</td></tr>)}</tbody></table>
    {st ? <div className="row wrap mt" role="group" aria-label="Languages that come first">{r.data!.known.map(c => <button key={c} className={'chip' + (langs.includes(c) ? ' on' : '')} aria-pressed={langs.includes(c)} disabled={!langs.includes(c) && langs.length >= 8} onClick={() => setLangs(langs.includes(c) ? langs.filter(x => x !== c) : [...langs, c])}>{langs.includes(c) ? `${langs.indexOf(c) + 1}. ` : ''}{lang(c)}</button>)}</div> : null}
    <div className="row mt"><StateBox v={st} set={pick} all={g.all} />
      <input className="wide" aria-label="Reason for the change" placeholder="Reason (kept in the audit)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
      <button className="btn sm prism" disabled={busy || !st || why.trim().length < 5} onClick={save}>Save</button></div></>}</Gate>
    {err ? <p className="small" role="alert">{err}</p> : null}</Card>;
}

export function PlacePayoutShares() {
  const { Card, Gate } = KIT; const r = useApi<{ on: boolean; states: ShareRow[] }>('/admin/places/payout-shares'); const g = useStates();
  const [st, setSt] = useState(''); const [pct, setPct] = useState(''); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const put = async (state: string, bps: number | null) => { setBusy(true); setErr(''); try { await api('/admin/places/payout-shares', { method: 'PUT', body: { state, creatorShareBps: bps, reason: why.trim() } }); setWhy(''); r.reload(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
  const n = Number(pct); const okPct = pct.trim() !== '' && Number.isFinite(n) && n >= 0 && n <= 100;
  return <Card title="Creator share by state"><Gate rs={[r]}>{() => <>
    {r.data!.on ? null : <TurnOn k="placePayouts" title="Creator share by state" then={r.reload} />}<p className="small muted">Sales by creators of these states use the share below. A creator’s or a campaign’s own rule still comes first. A state not listed follows all India.</p>
    {r.data!.states.length ? <table className="wide"><thead><tr><th>State</th><th>Creator share</th><th>Set by</th><th></th></tr></thead><tbody>
      {r.data!.states.map(x => <tr key={x.state}><td>{g.name(x.state)}</td><td>{x.creatorShareBps / 100}%</td><td className="small muted">{x.by}: {x.reason}</td><td><button className="btn sm ghost" disabled={busy || why.trim().length < 5} onClick={() => put(x.state, null)}>Back to all India</button></td></tr>)}</tbody></table> : <p className="small muted">No state has its own share: all India.</p>}
    <div className="row mt"><StateBox v={st} set={setSt} all={g.all} />
      <input aria-label="Creator share in percent" placeholder="Creator share %" inputMode="decimal" value={pct} onChange={e => setPct(e.target.value)} />
      <input className="wide" aria-label="Reason for the change" placeholder="Reason (kept in the audit)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
      <button className="btn sm prism" disabled={busy || !st || !okPct || why.trim().length < 5} onClick={() => put(st, Math.round(n * 100))}>Save</button></div></>}</Gate>
    {err ? <p className="small" role="alert">{err}</p> : null}</Card>;
}
