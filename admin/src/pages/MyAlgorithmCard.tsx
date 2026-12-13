/* Your algorithm (features.myAlgorithm, OFF; owner 13 Dec): people choose topics to see more or less of, and may switch their own tuning off. This card: the master switch,
   how strong a choice is, how many topics, and which are suggested. The ranking itself stays in Ranking. GET/PUT /admin/my-algorithm (config perm, kept in the history). */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Cfg = { moreBy: number; lessBy: number; maxTopics: number; suggested: string[]; limits: Record<'moreBy' | 'lessBy' | 'maxTopics', [number, number]>; switch: boolean; topics: { id: string; name: string }[] };
type Base = { features?: Record<string, unknown> };

export function MyAlgorithmCard() {
  const { Card, Toggle, Pill } = KIT;
  const [c, setC] = useState<Cfg | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setC(await api<Cfg>('/admin/my-algorithm')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!c) return <Card title="Your algorithm"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(null); try { await f(); await load(); setMsg(done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  // The settings are read again right before: a change somebody else just made is not sent back as it was.
  const flip = () => run(async () => { const { layers } = await api<{ layers: Record<string, Base> }>('/admin/config/layers'); const base = layers.base ?? {};
    await api('/admin/config/base', { method: 'PUT', body: { ...base, features: { ...base.features, myAlgorithm: !c.switch } } }); }, c.switch ? 'Switched off. Every feed is sorted the usual way.' : 'Switched on.');
  const save = () => run(() => api('/admin/my-algorithm', { method: 'PUT', body: { moreBy: c.moreBy, lessBy: c.lessBy, maxTopics: c.maxTopics, suggested: c.suggested } }), 'Saved (kept in the history).');
  const num = (k: 'moreBy' | 'lessBy' | 'maxTopics', label: string) => <label className="row small">{label} <input type="number" min={c.limits[k][0]} max={c.limits[k][1]} value={c[k]} onChange={e => setC({ ...c, [k]: +e.target.value })} /></label>;
  return <Card title="Your algorithm" extra={<Pill tone={c.switch ? 'mint' : 'amber'}>{c.switch ? 'ON' : 'OFF'}</Pill>}>
    <p className="muted small">People choose topics they want more or less of in For you and Flicks, and can switch their own tuning off. It is added after the ranking; off, every feed is sorted as before. Nothing is hidden, and the topics are not used for ads.</p>
    <Toggle on={c.switch} disabled={busy} label="Your algorithm" onClick={flip} />
    <div className="row">{num('moreBy', '“More” raises a post by (%)')}{num('lessBy', '“Less” lowers a post by (%)')}{num('maxTopics', 'Topics per person, at most')}</div>
    <p className="small">Suggested topics</p>
    <div className="row">{c.topics.map(t => <label key={t.id} className="row small"><input type="checkbox" checked={c.suggested.includes(t.id)} onChange={e => setC({ ...c, suggested: e.target.checked ? [...c.suggested, t.id] : c.suggested.filter(x => x !== t.id) })} /> {t.name}</label>)}</div>
    <button className="btn sm" disabled={busy} onClick={save}>Save</button>{msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}
