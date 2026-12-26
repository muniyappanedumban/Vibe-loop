/* Photo Maker themes: which show, their order and names, and quotes your staff wrote. GET/PUT /admin/maker/photo. The switch and the free and paid rules are on the same page. */
import { useState } from 'react';
import { KIT } from '../App';
import { Quiet } from '../TurnOn';
import { api, useApi } from '../api';

type Theme = { key: string; name: string; on: boolean }; type View = { themes: Theme[]; quotes: string[] };
export function PhotoThemes() {
  const { Card, Toggle } = KIT; const r = useApi<View>('/admin/maker/photo'); const [e, setE] = useState<{ themes: Theme[]; quotes: string } | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  if (!r.data) return <Quiet r={r} title="Photo Maker: themes and quotes" />; const v = e ?? { themes: r.data.themes, quotes: r.data.quotes.join('\n') };
  const edit = (i: number, x: Partial<Theme>) => setE({ ...v, themes: v.themes.map((t, n) => (n === i ? { ...t, ...x } : t)) });
  const move = (i: number, d: number) => { const a = [...v.themes]; [a[i], a[i + d]] = [a[i + d], a[i]]; setE({ ...v, themes: a }); };
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/maker/photo', { method: 'PUT', body: { themes: v.themes, quotes: v.quotes.split('\n').map(q => q.trim()).filter(Boolean) } }); setMsg('Saved successfully.'); setE(null); r.reload(); } catch (x) { setMsg(x instanceof Error ? x.message : 'That did not work'); } setBusy(false); };
  return <Card title="Photo Maker: themes and quotes">
    {msg && <p className="note" role="status">{msg}</p>}
    <p className="note">The phone makes the picture; no photo comes to the server. Hide, rename or move a theme here. Quotes must be your own words or free to use, one on each line, up to 90 letters.</p>
    <table><thead><tr><th>Theme</th><th>Shown</th><th>Order</th></tr></thead><tbody>{v.themes.map((t, i) => <tr key={t.key}><td><input aria-label={`Name of ${t.key}`} maxLength={30} value={t.name} disabled={busy} onChange={x => edit(i, { name: x.target.value })} /></td>
      <td><Toggle label={`Show ${t.name}`} on={t.on} disabled={busy} onClick={() => edit(i, { on: !t.on })} /></td>
      <td><div className="row"><button className="btn sm ghost" disabled={busy || !i} aria-label={`Move ${t.name} up`} onClick={() => move(i, -1)}>Up</button><button className="btn sm ghost" disabled={busy || i === v.themes.length - 1} aria-label={`Move ${t.name} down`} onClick={() => move(i, 1)}>Down</button></div></td></tr>)}</tbody></table>
    <textarea className="mt" aria-label="Quotes" rows={5} placeholder="One quote on each line" value={v.quotes} disabled={busy} onChange={x => setE({ ...v, quotes: x.target.value })} />
    <div className="row mt"><button className="btn sm prism" disabled={busy || !e || v.themes.some(t => t.name.trim().length < 2)} onClick={save}>Save themes</button>{e ? <button className="btn sm ghost" onClick={() => setE(null)}>Undo changes</button> : null}</div>
  </Card>;
}
