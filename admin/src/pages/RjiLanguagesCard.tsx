/* What RAJI can really do in each Indian language, and who checked it (RAJI command 04 and 21). Server: rji_languages.py.
   A tick is a person's word: "I tried this with somebody who speaks the language". What isn't on the server can't be ticked. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { OwnPlaces } from './OutsideParts';

type Row = { code: string; name: string; native: string; by?: string; at?: string; abilities: Record<string, { there: boolean; what: string; checked: boolean }> };
type Doc = { onlyChecked: boolean; abilities: string[]; rows: Row[]; engines: { part: string; name: string; licence: string; note: string; there: boolean }[]; note: string };
const NAMES: Record<string, string> = { app: 'App words', answers: 'Answers', translation: 'Translation', listening: 'Listening', speaking: 'Speaking', script: 'Own script', search: 'Search', safety: 'Safety words' };

export default function RjiLanguagesCard() {
  const { Card, Pill, Toggle } = KIT;
  const [d, setD] = useState<Doc | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const run = async (go: () => Promise<Doc>) => { setBusy(true); setErr(''); try { setD(await go()); } catch (e) { setErr(e instanceof Error ? e.message : 'That didn’t work'); } finally { setBusy(false); } };
  useEffect(() => { void run(() => api<Doc>('/admin/rji/languages')); }, []);
  if (!d) return <Card title="Languages: what works"><p role="status">{err || 'Loading…'}</p></Card>;
  const tick = (r: Row, a: string) => run(() => api<Doc>(`/admin/rji/languages/${r.code}`, { method: 'PUT', body: { checked: d.abilities.filter(x => r.abilities[x].checked !== (x === a)) } }));
  const n = d.rows.filter(r => r.abilities.answers?.checked).length;
  return <>
    <Card title="Languages: what works" extra={<Pill tone={n ? 'mint' : 'amber'}>{`${n} of ${d.rows.length} checked for answers`}</Pill>}>
      <p className="muted">{d.note}</p>{err ? <p role="alert">{err}</p> : null}
      <p><Toggle on={d.onlyChecked} label="answer only in checked languages" disabled={busy} onClick={() => run(() => api<Doc>('/admin/rji/languages', { method: 'PUT', body: { onlyChecked: !d.onlyChecked } }))} /> Answer only in checked languages, else in English</p>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Language</th>{d.abilities.map(a => <th key={a}>{NAMES[a] ?? a}</th>)}<th>Checked by</th></tr></thead><tbody>
        {d.rows.map(r => <tr key={r.code}><td>{r.name}<br /><span className="muted">{r.native}</span></td>
          {d.abilities.map(a => { const x = r.abilities[a]; return <td key={a}>{x.there
            ? <label title={x.what}><input type="checkbox" aria-label={`${r.name}: ${NAMES[a] ?? a} checked`} checked={x.checked} disabled={busy} onChange={() => tick(r, a)} /> {x.checked ? 'Checked' : 'Not checked'}</label>
            : <span className="muted" title={x.what}>Not there</span>}</td>; })}
          <td>{r.by ? `${r.by}, ${r.at}` : 'Nobody yet'}</td></tr>)}</tbody></table></div></Card>
    <Card title="Speech, translation and model programs"><div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>For</th><th>Program</th><th>Licence</th><th>On this server</th></tr></thead><tbody>
      {d.engines.map(e => <tr key={e.part}><td>{NAMES[e.part] ?? e.part}</td><td>{e.name}</td><td>{e.licence} <span className="muted">{e.note}</span></td><td><Pill tone={e.there ? 'mint' : 'amber'}>{e.there ? 'there' : 'not there'}</Pill></td></tr>)}</tbody></table></div></Card>
    <OwnPlaces />
  </>;
}
