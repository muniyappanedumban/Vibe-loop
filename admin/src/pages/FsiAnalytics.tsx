/* FSI-9 analytics (analytics.read): feed quality, preference choices and interest performance per module and state.
   Aggregates only. Active users and retention live in Analytics; search quality in the Search tab (/admin/search/stats). */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi, downloadCsv } from '../api';
import { Fresh } from '../Fresh';
import { PageActions } from '../PageHead';

type Feed = { available: boolean; views?: number; uniqueViewers?: number; watchMinutes?: number; avgWatchSec?: number | null; completionRate?: number | null;
  fromSearch?: number; repetitionRate?: number | null; diversity?: number | null; diversityNote?: string; ctrNote?: string; note?: string };
type Kind = { total: number; byType: Record<string, number> };
type Head = { peopleWithInterests: number; interested: number; notInterested: number; hidden: number; muted: number };
type Rep = { feed: Feed; prefs: { interested: Kind; ni: Kind; hide: Kind; mute: Kind; notInterestedReasons: Record<string, number> };
  interests: { id: string; name: string; active: boolean; people: number | null; fewPeople: boolean; posts: number; views: number; completionRate: number | null }[];
  compare: Record<string, Head>; privacy: string };
const pct = (x: number | null | undefined) => x == null ? '—' : `${Math.round(x * 1000) / 10}%`;

export function FsiAnalytics({ module }: { module: 'glow' | 'hush' }) {
  const { Card, Gate, Kpi } = KIT;
  const [days, setDays] = useState(7); const [state, setState] = useState(''); const [err, setErr] = useState<string | null>(null);
  const q = `module=${module}&days=${days}${state ? `&state=${state}` : ''}`;
  const r = useApi<Rep>(`/admin/fsi/analytics?${q}`);
  return <>
    <Card title="Filters" extra={<PageActions><button className="btn sm ghost" onClick={() => downloadCsv(`/admin/fsi/analytics.csv?${q}`, `feed-analytics-${module}-${days}d.csv`).catch(e => setErr(e.message))}>Download CSV</button></PageActions>}>
      <div className="row"><select aria-label="Days" value={days} onChange={e => setDays(+e.target.value)}>{[1, 7, 15, 30, 90].map(d => <option key={d} value={d}>Last {d} day{d > 1 ? 's' : ''}</option>)}</select>
        <input aria-label="State (TN) — empty = all" placeholder="State (TN) — empty = all" value={state} maxLength={4} onChange={e => setState(e.target.value.toUpperCase().replace(/[^A-Z]/g, ''))} /></div>
      {err && <p className="small">{err}</p>}
    </Card>
    <Gate rs={[r]}>{() => { const d = r.data!; const f = d.feed; return <>
      {f.available ? <Card title="Feed" extra={<Fresh r={r} />}>
        <div className="kpis"><Kpi label="Views" value={String(f.views)} sub={`${f.uniqueViewers} people`} /><Kpi label="Watch time" value={`${f.watchMinutes} min`} sub={`avg ${f.avgWatchSec ?? '—'} s`} />
          <Kpi label="Completion" value={pct(f.completionRate)} /><Kpi label="From search" value={String(f.fromSearch)} />
          <Kpi label="Repeats" value={pct(f.repetitionRate)} sub="same post, another day" /><Kpi label="Diversity" value={f.diversity == null ? '—' : String(f.diversity)} /></div>
        <p className="note">{f.diversityNote} {f.ctrNote}</p></Card> : <Card title="Feed"><p className="muted">{f.note ?? 'No view data yet.'}</p></Card>}
      <Card title="Hush vs Glow" extra={<Fresh r={r} />}>
        <table className="tbl"><thead><tr><th /><th>People with interests</th><th>Interested</th><th>Not interested</th><th>Hidden</th><th>Muted</th></tr></thead><tbody>
          {Object.entries(d.compare).map(([m, h]) => <tr key={m}><td><b>{m === 'glow' ? 'Glow' : 'Hush'}</b></td><td>{h.peopleWithInterests}</td><td>{h.interested}</td><td>{h.notInterested}</td><td>{h.hidden}</td><td>{h.muted}</td></tr>)}
        </tbody></table></Card>
      <Card title="Choices people made" extra={<Fresh r={r} />}>
        <table className="tbl"><tbody>{(['interested', 'ni', 'hide', 'mute'] as const).map(k => <tr key={k}><td><b>{{ interested: 'Interested', ni: 'Not interested', hide: 'Hidden', mute: 'Muted' }[k]}</b></td>
          <td>{d.prefs[k].total}</td><td className="muted small">{Object.entries(d.prefs[k].byType).map(([t, n]) => `${t} ${n}`).join(' · ') || '—'}</td></tr>)}
          <tr><td><b>Not interested — why</b></td><td colSpan={2} className="muted small">{Object.entries(d.prefs.notInterestedReasons).map(([t, n]) => `${t.replace(/_/g, ' ')} ${n}`).join(' · ') || '—'}</td></tr>
        </tbody></table></Card>
      <Card title="Interests" extra={<Fresh r={r} />}>
        <table className="tbl"><thead><tr><th>Interest</th><th>People</th><th>Posts</th><th>Views</th><th>Completion</th></tr></thead><tbody>
          {d.interests.map(i => <tr key={i.id} className={i.active ? '' : 'muted'}><td>{i.name}</td><td>{i.people ?? (i.fewPeople ? 'fewer than 20' : 0)}</td><td>{i.posts}</td><td>{i.views}</td><td>{pct(i.completionRate)}</td></tr>)}
        </tbody></table><p className="note">{d.privacy}</p></Card></>; }}</Gate>
  </>;
}
