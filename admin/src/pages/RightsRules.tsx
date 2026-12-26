/* Rules of the rights registry, a check of one item, and filing records for library items that have none. Loosening a rule can need a second person. */
import { useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { codeWord } from '../plainWords';

export type Rules = { enforce: boolean; platformCommercial: boolean; uploadReview: boolean; strikeLimit: number };
const ROWS: [Exclude<keyof Rules, 'strikeLimit'>, string][] = [['enforce', 'Only items with approved rights can be used'], ['platformCommercial', 'Refuse licences that forbid commercial use'], ['uploadReview', 'Uploaded sounds are reviewed first']];

export function RightsRules({ rules, reload }: { rules: Rules; reload: () => void }) {
  const { Card, Toggle } = KIT; const [limit, setLimit] = useState(''); const [c, setC] = useState({ type: 'sound', id: '' }); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (fn: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await fn()); reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const put = (body: Partial<Rules>) => go(async () => { await api('/admin/rights/settings', { method: 'PUT', body }); setLimit(''); return 'Saved successfully.'; });
  return <Card title="Rules">{ROWS.map(([k, l]) => <div key={k} className="row" style={{ justifyContent: 'space-between' }}><span>{l}</span><Toggle label={l} on={rules[k]} disabled={busy} onClick={() => put({ [k]: !rules[k] })} /></div>)}
    <div className="row mt"><label>Strikes before somebody counts as a repeat infringer: {rules.strikeLimit} <input type="number" min={1} max={20} value={limit} onChange={e => setLimit(e.target.value)} /></label><button className="btn sm" disabled={busy || !/^([1-9]|1\d|20)$/.test(limit)} onClick={() => put({ strikeLimit: Number(limit) })}>Save</button></div>
    <div className="row mt"><select aria-label="Kind" value={c.type} onChange={e => setC({ ...c, type: e.target.value })}>{['sound', 'preset', 'sticker', 'font', 'image', 'video', 'other'].map(t => <option key={t} value={t}>{codeWord(t)}</option>)}</select><input aria-label="Id of the item" placeholder="Id of the item" maxLength={60} value={c.id} onChange={e => setC({ ...c, id: e.target.value })} />
      <button className="btn sm ghost" disabled={busy || !c.id.trim()} onClick={() => go(async () => ((await api<{ usable: boolean }>(`/admin/rights/check?type=${c.type}&refId=${encodeURIComponent(c.id.trim())}`)).usable ? 'This item can be used.' : 'This item can’t be used.'))}>May it be used?</button></div>
    <p className="mt"><button className="btn sm ghost" disabled={busy} onClick={() => go(async () => { const { filed } = await api<{ filed: Record<string, number> }>('/admin/rights/backfill', { method: 'POST' }); return `Records filed for review: ${Object.values(filed).reduce((a, n) => a + n, 0)}`; })}>File records for library items that have none</button></p>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
