/* LoopVib Sites (vl9, 21 Dec): every site people made, hide or show one, free download formats, sites per person, and the custom domains
   waiting to be connected. Switches stay on the Switch desk; prices stay on the Prices page (section "sites"). Nothing here charges anyone. */
import { useState } from 'react';
import { KIT, useMay } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';

type Row = { id: string; owner: string; kind: string; title: string; slug: string; published: boolean; hidden: boolean; created: number; paid: string[] };
type List = { total: number; sites: Row[]; settings: { free: string[]; max: number }; formats: Record<string, string> };
type Dom = { domains: { domain: string; site: string; slug: string; owner: string; state: string; checked: number | null }[] };
const SW = ['sites', 'sitesResume', 'sitesBusiness', 'sitesBio', 'sitesCards', 'sitesIdCards', 'sitesDownloads', 'sitesPrint', 'sitesRaji', 'sitesVersions', 'sitesDomains', 'sitesSeo', 'sitesAnalytics', 'sitesForms'];

export function SitesDesk() {
  const { Card, Pill, ApiErr, Search } = KIT;
  const [q, setQ] = useState(''); const [at, setAt] = useState(0); const [msg, setMsg] = useState('');
  const r = useApi<List>(`/admin/sites?q=${encodeURIComponent(q)}&offset=${at}`); const seeDomains = useMay()('config.read'); const d = useApi<Dom>(seeDomains ? '/admin/sites/domains' : null);
  const [free, setFree] = useState<string[] | null>(null); const [max, setMax] = useState<number | null>(null);
  const s = r.data?.settings; const f = free ?? s?.free ?? []; const m = max ?? s?.max ?? 20;
  const run = async (p: Promise<unknown>, ok: string) => { try { await p; setMsg(ok); r.reload(); } catch (e) { setMsg('Error: ' + (e as Error).message); } };
  return <>
    <Card title="LoopVib Sites">
      <p className="note">Resume websites, business sites, link pages, visiting cards and staff or event ID cards. What a download costs is on the page <a href="#/workpricing">All prices</a>, under “sites”.</p>
      <SwitchHere k={SW} />
      {msg ? <p className="note">{msg}</p> : null}
      <h3>Downloads and limits</h3>
      <p className="note">A format ticked here is free for everyone; the rest open only after payment at the price you set.</p>
      <div className="row wrap">{Object.keys(r.data?.formats ?? {}).map(k => <label key={k} className="check"><input type="checkbox" checked={f.includes(k)} onChange={e => setFree(e.target.checked ? [...f, k] : f.filter(x => x !== k))} /> {k.toUpperCase()} free</label>)}</div>
      <label>Sites per person <input type="number" min={1} max={500} value={m} onChange={e => setMax(+e.target.value)} /></label>
      <button className="btn sm" onClick={() => run(api('/admin/sites/settings', { method: 'PUT', body: { free: f, max: m } }), 'Saved')}>Save</button>
    </Card>
    <Card title="Sites people made">
      <Search v={q} set={v => { setQ(v); setAt(0); }} ph="Name or link name" />
      {r.error ? <ApiErr msg={r.error} off={r.off} retry={r.reload} /> : null}
      <table><thead><tr><th>Name</th><th>Kind</th><th>Link</th><th>State</th><th>Paid</th><th></th></tr></thead><tbody>
        {(r.data?.sites ?? []).map(x => <tr key={x.id}><td>{x.title}</td><td>{codeWord(x.kind)}</td><td>/s/{x.slug}</td>
          <td>{x.hidden ? <Pill tone="red">hidden</Pill> : x.published ? <Pill tone="mint">published</Pill> : <Pill tone="gray">draft</Pill>}</td><td>{x.paid.join(', ') || '—'}</td>
          <td><button className="btn sm" onClick={() => run(api(`/admin/sites/${x.id}/hide?hide=${!x.hidden}`, { method: 'PUT' }), x.hidden ? 'Shown again' : 'Hidden')}>{x.hidden ? 'Show' : 'Hide'}</button></td></tr>)}
      </tbody></table>
      {r.data && !r.data.sites.length ? <p className="muted">{q.trim() ? 'No site found.' : 'No sites yet.'}</p> : null}
      {r.data && r.data.total > 200 ? <div className="row small"><span className="muted">{at + 1} to {Math.min(at + 200, r.data.total)} of {r.data.total}</span>{at ? <button className="btn sm ghost" onClick={() => setAt(at - 200)}>Back</button> : null}{at + 200 < r.data.total ? <button className="btn sm ghost" onClick={() => setAt(at + 200)}>Next 200</button> : null}</div> : null}
    </Card>
    {seeDomains ? <Card title="Custom domains">
      <p className="note">A web address shows “verified” when its owner has proved it is theirs. Staff then connect it by hand.</p>
      {d.error ? <ApiErr msg={d.error} off={d.off} retry={d.reload} /> : null}
      <table><thead><tr><th>Domain</th><th>Site</th><th>State</th></tr></thead><tbody>
        {(d.data?.domains ?? []).map(x => <tr key={x.domain}><td>{x.domain}</td><td>/s/{x.slug}</td><td>{x.state === 'verified' ? <Pill tone="mint">verified</Pill> : <Pill tone="gray">waiting</Pill>}</td></tr>)}
      </tbody></table>
      {d.data && !d.data.domains.length ? <p className="muted">No domains yet.</p> : null}
    </Card> : null}
  </>;
}
