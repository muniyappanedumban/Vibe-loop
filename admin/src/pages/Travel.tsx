/* Places and travel (R154). One click per switch: everyone, Glow, Hush. The same switches as the feature registry and the config layers
   (state, city, plan, language, share of people), so nothing is kept twice. GET /admin/travel · PUT /admin/travel/switch, /account ·
   POST /admin/travel/places, /starter · DELETE /admin/travel/places */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Row = { key: string; title: string; on: boolean; glow: boolean; hush: boolean };
type View = { switches: Row[]; areas: { area: string; places: number; at: number }[]; starter: string };

export function TravelPage() {
  const { Card, Pill, Toggle, Gate } = KIT;
  const r = useApi<View>('/admin/travel');
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [who, setWho] = useState(''); const [sure, setSure] = useState('');
  const run = async (f: () => Promise<unknown>, ok: string) => {
    if (busy) return;
    setBusy(true); setMsg('');
    try { await f(); setMsg(ok); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); }
    r.reload(); setBusy(false);
  };
  const flip = (s: Row, side: 'glow' | 'hush' | undefined, on: boolean) =>
    run(() => api('/admin/travel/switch', { method: 'PUT', body: { key: s.key, ...(side ? { side } : {}), on } }), `${s.title}${side ? ` in ${side === 'glow' ? 'Glow' : 'Hush'}` : ''} is ${on ? 'on' : 'off'}`);
  const file = async (f?: File) => { if (f) await run(async () => api('/admin/travel/places', { method: 'POST', body: JSON.parse(await f.text()) }), 'Places loaded'); };

  return <Gate rs={[r]}>{() => {
    const all = r.data!.switches[0]?.on;
    return <>
      {msg && <p className="note" role="status">{msg}</p>}
      <Card title="Switches" extra={<Pill tone={all ? 'mint' : 'gray'}>{all ? 'on' : 'off'}</Pill>}>
        <p className="note">Off here means off for everybody. When something is on, each person can still switch it off for themselves, in Glow and in Hush apart. “Everything” must be on for the others to work, except 360°, which works alone.</p>
        <table><thead><tr><th>What</th><th>Everyone</th><th>In Glow</th><th>In Hush</th></tr></thead><tbody>
          {r.data!.switches.map(s => <tr key={s.key}><td><b>{s.title}</b></td>
            <td><Toggle label={`${s.title} for everyone`} on={s.on} onClick={() => flip(s, undefined, !s.on)} /></td>
            <td><Toggle label={`${s.title} in Glow`} on={s.glow} onClick={() => flip(s, 'glow', !s.glow)} /></td>
            <td><Toggle label={`${s.title} in Hush`} on={s.hush} onClick={() => flip(s, 'hush', !s.hush)} /></td></tr>)}
        </tbody></table>
        <p className="note">For one state, city, plan or language, or a share of people: <a className="link" href="#/registry">Feature registry</a>. Partner keys: <a className="link" href="#/plugs">Plugs</a>.</p>
      </Card>
      <div className="grid g2">
        <Card title="One account">
          <p className="note">Close Places and travel for one account, or open it again. It cannot open what is off for everybody.</p>
          <input className="mono" aria-label="Account ID" placeholder="Account ID" value={who} onChange={e => setWho(e.target.value.trim())} />
          <div className="row mt">
            {[true, false].map(closed => <button key={String(closed)} className={'btn sm ' + (closed ? 'danger' : 'ghost')} disabled={busy || who.length < 2}
              onClick={() => run(() => api('/admin/travel/account', { method: 'PUT', body: { userId: who, closed } }), closed ? 'Closed for this account' : 'Open again for this account')}>{closed ? 'Close' : 'Open again'}</button>)}
          </div>
        </Card>
        <Card title="Places">
          <p className="note">Public places from OpenStreetMap files. A new file for an area replaces the old one. One file holds up to 5,000 places (1 MB).</p>
          <table><tbody>
            {r.data!.areas.map(a => <tr key={a.area}><td><b>{a.area}</b></td><td>{a.places.toLocaleString('en-IN')} places</td>
              <td className="muted">{new Date(a.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' })}</td>
              <td className="r"><button className="btn sm danger" disabled={busy} onClick={() => { if (sure !== a.area) { setSure(a.area); return; } setSure(''); void run(() => api(`/admin/travel/places?area=${encodeURIComponent(a.area)}`, { method: 'DELETE' }), `${a.area} removed`); }}>{sure === a.area ? `Yes, remove all places of ${a.area}` : 'Remove'}</button></td></tr>)}
            {!r.data!.areas.length && <tr><td className="empty">No places yet. Posts show no place details until you load some.</td></tr>}
          </tbody></table>
          <div className="row mt">
            <button className="btn sm prism" disabled={busy} onClick={() => run(() => api('/admin/travel/starter', { method: 'POST' }), `${r.data!.starter} loaded`)}>Load {r.data!.starter}</button>
            <label className="btn sm ghost">Load a file<input type="file" accept=".json" hidden onChange={e => { void file(e.target.files?.[0]); e.target.value = ''; }} /></label>
          </div>
          <p className="note">© OpenStreetMap contributors</p>
        </Card>
      </div>
    </>;
  }}</Gate>;
}
