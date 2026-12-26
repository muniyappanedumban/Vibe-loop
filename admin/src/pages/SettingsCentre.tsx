/* The settings centre (switch settingsCentre, OFF: not there): 24 kinds of settings, each with the one place where it is kept. No value is copied here. GET /admin/settings-centre */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';

type Place = { name: string; href: string; about: string; mayChange: boolean; last: { by: string; at: number } | null };
type Centre = { seesHistory: boolean; kinds: { name: string; service: string; scope: string; places: Place[] }[] };
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });

export function SettingsCentre() {
  const { Card } = KIT; const r = useApi<Centre>('/admin/settings-centre'); const [q, setQ] = useState(''); const d = r.data; if (!d) return null;
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean); const kinds = d.kinds.filter(k => { const t = [k.name, k.service, k.scope, ...k.places.flatMap(p => [p.name, p.about])].join(' ').toLowerCase(); return words.every(w => t.includes(w)); });
  return <Card title="Settings centre">
    <p className="note">Every kind of setting and the one page where it is kept. Open the page to see the value, change it, or cancel.</p>
    <input type="search" aria-label="Search the kinds of settings" placeholder="For example: tax, zone, banner" value={q} onChange={e => setQ(e.target.value)} />
    {kinds.length ? <table className="stack mt"><thead><tr><th>Kind</th><th>For</th><th>Can differ by</th><th>Where it is kept</th></tr></thead><tbody>{kinds.map(k => <tr key={k.name}><td><b>{k.name}</b></td><td data-l="For">{k.service}</td><td data-l="Can differ by">{k.scope}</td>
      <td data-l="Where it is kept">{k.places.map(p => <div key={p.href} style={{ marginBottom: 6 }}><a className="link" href={p.href}>{p.name}</a> <span className="small muted">{p.about}. {p.mayChange ? '' : 'You can only look. '}{p.last ? `Last change: ${day(p.last.at)}, ${p.last.by}` : d.seesHistory && p.mayChange ? 'No change in the last year' : ''}</span></div>)}</td></tr>)}</tbody></table>
      : <p className="muted mt">Nothing fits. Try another word.</p>}
  </Card>;
}
