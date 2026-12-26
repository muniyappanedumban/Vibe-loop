/* ADMIN-2 India location DB: 36 states/UTs (fixed), districts + PIN codes (CSV import; demo rows until real data).
   GET /admin/geo/summary, POST /admin/geo/import, POST /admin/geo/demo/clear (config perm; audited); GET /geo/pin/{pin}. */
import { sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { GeoReady } from './GeoReady';
import { codeWord } from '../plainWords';

type Sum = { states: { code: string; name: string; kind: string; gstCode: string; districts: number; pincodes: number }[]; totals: { districts: number; pincodes: number; demoRows: number; pincodesWithLocation?: number } };

export function GeoIndia() {
  const { Card, Pill } = KIT;
  const sum = useApi<Sum>('/admin/geo/summary');
  const [kind, setKind] = useState<'districts' | 'pincodes'>('pincodes'); const [csv, setCsv] = useState(''); const [pin, setPin] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const go = async (fn: () => Promise<string>) => { try { setMsg(await fn()); sum.reload(); } catch (e) { setMsg((e as Error).message); } };
  const t = sum.data?.totals;
  return (
    <div className="grid">
      {msg ? <p className="small">{msg}</p> : null}
      <Card title="India locations" extra={t ? <span className="small muted">{t.districts} districts · {t.pincodes} PIN codes · {t.pincodesWithLocation ?? 0} with a place point{t.demoRows ? ` · ${t.demoRows} of them starter rows, until the full list is imported` : ''}</span> : null}>
        {!sum.data ? <p className="muted">{sum.error ?? 'Loading…'}</p> : (
          <table><thead><tr><th>State / UT</th><th>Code</th><th>GST</th><th>Districts</th><th>PIN codes</th></tr></thead>
            <tbody>{sum.data.states.map(s => <tr key={s.code}><td>{s.name} {s.kind === 'ut' ? <Pill tone="amber">UT</Pill> : null}</td><td>{s.code}</td><td>{s.gstCode}</td><td>{s.districts}</td><td>{s.pincodes}</td></tr>)}</tbody></table>)}
      </Card>
      {sum.data ? <GeoReady codes={sum.data.states.map(s => s.code)} /> : null}
      <Card title="Import CSV">
        <p className="muted small">Columns of the file, in this order: {kind === 'districts' ? 'state code, name' : 'PIN, state code, district, post office, latitude, longitude'}. Places that are already there are updated. If one row is wrong, nothing is saved.</p>
        <div className="row">{(['pincodes', 'districts'] as const).map(k => <button key={k} className={'btn sm ' + (kind === k ? 'prism' : 'ghost')} aria-pressed={kind === k} onClick={() => setKind(k)}>{codeWord(k)}</button>)}</div>
        <textarea rows={8} style={{ width: '100%', fontFamily: 'monospace' }} value={csv} onChange={e => setCsv(e.target.value)} />
        <div className="row mt">
          <button className="btn sm prism" disabled={csv.trim().length < 3} onClick={() => go(async () => { const r = await api<{ added: number; updated: number }>('/admin/geo/import', { method: 'POST', body: { kind, csv } }); setCsv(''); return `Imported: ${r.added} added, ${r.updated} updated`; })}>Import</button>
          <button className="btn sm ghost" disabled={!t?.demoRows} onClick={() => go(async () => { if (!await sure('Remove the starter districts and PIN codes?')) return 'Cancelled'; await api('/admin/geo/demo/clear', { method: 'POST' }); return 'Starter rows removed'; })}>Remove starter rows</button>
        </div>
      </Card>
      <Card title="PIN lookup">
        <div className="row"><input placeholder="6-digit PIN" value={pin} onChange={e => setPin(e.target.value)} />
          <button className="btn sm ghost" disabled={!/^\d{6}$/.test(pin.trim())} onClick={() => go(async () => { const r = await api<{ district: string; office: string; state: { name: string } }>(`/geo/pin/${pin.trim()}`); return `${pin}: ${r.office || '—'}, ${r.district}, ${r.state?.name}`; })}>Look up</button></div>
      </Card>
    </div>
  );
}
