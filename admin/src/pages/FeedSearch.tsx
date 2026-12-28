/* FSI-8 Feed & Search control (config perm; every save audited and versioned server-side). Separate settings for Glow
   and Hush. Ranking: weights, windows, cold start, seen penalty, discovery share, history + rollback
   (/admin/ranking/*). Search: synonym groups (Kovai / கோவை / Coimbatore), restricted words, and a test tool that runs
   the real search as you (/admin/search/*). */
import { useEffect, useState } from 'react';
import PulseCard from './PulseCard';
import { TopicRules } from './ListDesks';
import { KIT } from '../App';
import { codeWord, keyInWords } from '../plainWords';
import { WEIGHT, moved, wName } from '../rankWords';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';
import { SearchCategories } from './SearchCategories';
import { Interests } from './Interests';
import { FsiAnalytics } from './FsiAnalytics';

type Cfg = { version: number; weights: Record<string, number> } & Record<string, unknown>;
type CfgRes = { module: string; current: Cfg; defaults: Cfg; limits: Record<string, [number, number]>; presets?: Record<string, Record<string, number>>; surfaces?: string[] };
type Sim = { people: number; top: number; keptShare: number | null; placesChanged: number; authorsNow: number; authorsAfter: number };
type Hist = { version: number; by: string; at: number; note: string };
type Hit = { type: string; id: string; title: string; sub: string; match: string };
type Test = { normalized: string; expandedWith: string[]; results: Hit[]; related: Hit[]; restricted?: boolean };
const NUM: Record<string, [string, string]> = { activityDays: ['Days of history we look at', 'What somebody did in these days decides their feed.'], seenDays: ['Days a post counts as seen', 'A post they saw is shown less for this long.'], seenPenalty: ['How far a seen post sinks', '0 = not at all, 1 = to the bottom.'],
  coldStartViews: ['Views before we know somebody', 'Until then a new person sees popular posts.'], discoveryShare: ['Posts from people they don’t follow', '0.3 means 3 of 10 posts.'], halfLifeHours: ['Hours until a post is half as fresh', 'Lower: older posts sink faster.'],
  maxPerAuthorPerPage: ['Most posts of one author on a page', 'So one person does not fill the feed.'], maxSameCategoryRun: ['Most posts in a row on one topic', 'So the feed stays mixed.'], pageSize: ['Posts loaded at a time', 'More is slower on a weak network.'], windowDays: ['Oldest post that may be shown (days)', 'Older posts are found by search only.'] };
const nName = (k: string) => NUM[k]?.[0] ?? keyInWords(k);
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function FeedSearch() {
  const { Card, Pill } = KIT;
  const [module, setModule] = useState<'glow' | 'hush'>('glow'); const [tab, setTab] = useState<'ranking' | 'search' | 'interests' | 'analytics'>('ranking');
  const [msg, setMsg] = useState<string | null>(null);
  const cfg = useApi<CfgRes>(`/admin/ranking/config?module=${module}`);
  const hist = useApi<Hist[]>(`/admin/ranking/history?module=${module}`);
  const syn = useApi<{ groups: string[][] }>(`/admin/search/synonyms?module=${module}`);
  const res = useApi<{ words: string[] }>(`/admin/search/restricted?module=${module}`);
  const [edit, setEdit] = useState<Record<string, number>>({}); const [w, setW] = useState<Record<string, number>>({}); const [note, setNote] = useState('');
  const [synText, setSynText] = useState(''); const [resText, setResText] = useState(''); const [q, setQ] = useState(''); const [test, setTest] = useState<Test | null>(null);
  useEffect(() => { setEdit({}); setW({}); setTest(null); }, [module]);
  useEffect(() => { if (syn.data) setSynText(syn.data.groups.map(g => g.join(', ')).join('\n')); }, [syn.data]);
  useEffect(() => { if (res.data) setResText(res.data.words.join('\n')); }, [res.data]);
  const go = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => { try { await fn(); setMsg(ok); after?.(); } catch (e) { setMsg((e as Error).message); } };
  const c = cfg.data?.current;
  return (
    <div className="grid">
      <Card title="Feed & Search" extra={<div className="row">
        {(['glow', 'hush'] as const).map(m => <button key={m} className={'btn sm ' + (module === m ? 'prism' : 'ghost')} aria-pressed={module === m} onClick={() => setModule(m)}>{m === 'glow' ? 'Glow' : 'Hush'}</button>)}
        <span className="muted small">|</span>
        {(['ranking', 'search', 'interests', 'analytics'] as const).map(t => <button key={t} className={'btn sm ' + (tab === t ? 'prism' : 'ghost')} aria-pressed={tab === t} onClick={() => setTab(t)}>{t === 'ranking' ? 'Recommendations' : t === 'search' ? 'Search' : t === 'interests' ? 'Interests' : 'Analytics'}</button>)}</div>}>
        <p className="muted small">Glow and Hush are tuned separately; one never changes the other. Every save is a new version you can roll back.</p>
        {msg ? <p className="small">{msg}</p> : null}
      </Card>
      {tab === 'analytics' ? <FsiAnalytics module={module} /> : tab === 'interests' ? <Interests module={module} /> : tab === 'ranking' ? <>
        <Card title="What decides the order of posts">
          {c && module === 'glow' && cfg.data?.presets?.content ? <div className="mb">
            <div className="row wrap"><button className="btn sm ghost" onClick={() => { setW({ ...c.weights, ...cfg.data!.presets!.content }); setNote(n => n || 'Content first'); }}>Content first</button>
              <button className="btn sm ghost" onClick={() => { setW({ ...c.weights, ...cfg.data!.defaults.weights }); setNote(n => n || 'As at the start'); }}>As at the start</button></div>
            <p className="muted small">Content first: a strong start, watched to the end, words people like and care in the post lead; friends still count, and nobody can pay for a place here. It only fills the numbers below. Try it, then press Save.</p>
            <SwitchHere k={['contentKeywords', 'rankingSimulator']} /></div> : null}
          {!c ? <p className="muted">{cfg.error ?? 'Loading…'}</p> : <table><tbody>
            {Object.keys(c.weights).map(k => <tr key={k}><td><b>{wName(k)}</b><div className="small muted">{WEIGHT[k]?.[1] ?? ''}</div></td>
              <td><input type="range" min={0} max={5} step={0.1} value={w[k] ?? c.weights[k]} onChange={e => setW({ ...w, [k]: +e.target.value })} aria-label={wName(k)} /></td>
              <td className="num">{(w[k] ?? c.weights[k]).toFixed(1)}</td></tr>)}
            {Object.keys(NUM).filter(k => k in c).map(k => <tr key={k}><td><b>{nName(k)}</b><div className="small muted">{NUM[k][1]}</div></td>
              <td colSpan={2}><input type="number" step="any" min={cfg.data!.limits[k]?.[0]} max={cfg.data!.limits[k]?.[1]} value={edit[k] ?? (c[k] as number)} onChange={e => setEdit({ ...edit, [k]: +e.target.value })} aria-label={nName(k)} />
                <span className="small muted"> {cfg.data!.limits[k]?.join('–')}</span></td></tr>)}
          </tbody></table>}
          {c && module === 'glow' && Object.keys(w).length ? <TryFirst w={w} was={c.weights} /> : null}
          <div className="row mt"><input aria-label="What changed and why" placeholder="What changed and why" value={note} onChange={e => setNote(e.target.value)} />
            <button className="btn sm prism" disabled={!Object.keys(edit).length && !Object.keys(w).length} onClick={() => go(() => api('/admin/ranking/config', { method: 'PUT', body: { module, note, changes: { ...edit, ...(Object.keys(w).length ? { weights: w } : {}) } } }),
              'Saved as a new version', () => { setEdit({}); setW({}); setNote(''); cfg.reload(); hist.reload(); })}>Save</button></div>
        </Card>
        {c && module === 'glow' ? <Profiles c={c} module={module} note={note} surfaces={cfg.data?.surfaces ?? ['feed', 'flicks']} done={() => { cfg.reload(); hist.reload(); }} /> : null}
        <Card title="History">
          {!hist.data?.length ? <p className="muted small">No changes yet — defaults are in use.</p> : <table><thead><tr><th>Version</th><th>By</th><th>When</th><th>Note</th><th /></tr></thead><tbody>
            {hist.data.map(h => <tr key={h.version}><td>v{h.version} {c && h.version === c.version ? <Pill tone="green">current</Pill> : null}</td><td>{h.by}</td><td className="small">{when(h.at)}</td><td className="small">{h.note}</td>
              <td>{c && h.version !== c.version ? <button className="btn sm ghost" onClick={() => go(() => api(`/admin/ranking/rollback/${h.version}?module=${module}`, { method: 'POST' }), `Rolled back to v${h.version}`, () => { cfg.reload(); hist.reload(); })}>Roll back</button> : null}</td></tr>)}
          </tbody></table>}
        </Card>
      </> : <>
        <Card title="Test a search">
          {module === 'glow' ? <><p className="muted small">With this on, posts that are really about the searched words come first, not only the newest ones.</p><SwitchHere k={'keywordSignal'} /></> : null}
          <div className="row"><input aria-label="e.g. kovai, கோவை, @handle" placeholder="e.g. kovai, கோவை, @handle" value={q} onChange={e => setQ(e.target.value)} />
            <button className="btn sm prism" disabled={!q.trim()} onClick={() => go(async () => setTest(await api<Test>(`/admin/search/test?module=${module}&q=${encodeURIComponent(q.trim())}`)), 'Results below')}>Run</button></div>
          {test ? <>
            <p className="small muted mt">Normalised: <code>{test.normalized}</code>{test.expandedWith.length ? <> · also searched: {test.expandedWith.join(', ')}</> : null}{test.restricted ? <> · <Pill tone="red">restricted word</Pill></> : null}</p>
            <table><thead><tr><th>Result</th><th>Type</th><th>Match</th></tr></thead><tbody>
              {test.results.map(r => <tr key={r.type + r.id}><td><b>{r.title}</b><div className="small muted">{r.sub}</div></td><td>{codeWord(r.type)}</td><td><Pill tone={r.match === 'exact' ? 'green' : 'amber'}>{r.match}</Pill></td></tr>)}
              {!test.results.length ? <tr><td colSpan={3} className="muted small">No direct results.</td></tr> : null}</tbody></table>
            {test.related.length ? <><p className="small mt"><b>Related (shown apart)</b></p><ul className="small">{test.related.map(r => <li key={r.type + r.id}>{r.title} · {codeWord(r.type)} · {r.match}</li>)}</ul></> : null}
          </> : null}
        </Card>
        {module === 'glow' ? <SearchCategories /> : null}
        <Card title="Synonyms and spellings">
          <p className="muted small">One group per line, words separated by commas. Searching any word also searches the others (labelled “synonym”, ranked after exact matches).</p>
          <textarea rows={8} style={{ width: '100%', fontFamily: 'monospace' }} aria-label="Synonyms" value={synText} onChange={e => setSynText(e.target.value)} />
          <div className="row mt"><button className="btn sm prism" onClick={() => go(() => api(`/admin/search/synonyms?module=${module}`, { method: 'PUT', body: { groups: synText.split('\n').map(l => l.split(',').map(x => x.trim()).filter(Boolean)).filter(g => g.length) } }), 'Saved successfully.', syn.reload)}>Save synonyms</button></div>
        </Card>
        <Card title="Restricted words">
          <p className="muted small">One per line. A search containing one returns nothing.</p>
          <textarea rows={6} style={{ width: '100%', fontFamily: 'monospace' }} aria-label="Blocked words" value={resText} onChange={e => setResText(e.target.value)} />
          <div className="row mt"><button className="btn sm prism" onClick={() => go(() => api(`/admin/search/restricted?module=${module}`, { method: 'PUT', body: { words: resText.split('\n').map(x => x.trim()).filter(Boolean) } }), 'Saved successfully.', res.reload)}>Save</button></div>
        </Card>
      </>}
      {tab === 'ranking' && module === 'glow' ? <PulseCard /> : null}
      {tab === 'interests' ? <TopicRules /> : null}
    </div>
  );
}

/** What these numbers would do, before they are saved: the first 20 posts of up to 20 people of this week, now and with the new numbers (rankingSimulator). Counts only, nobody is named. */
function TryFirst({ w, was }: { w: Record<string, number>; was: Record<string, number> }) {
  const [r, setR] = useState<Sim | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const now = JSON.stringify(w);
  useEffect(() => { setR(null); setMsg(''); }, [now]);
  const go = async () => { setBusy(true); setMsg(''); try { setR(await api<Sim>('/admin/ranking/simulate', { method: 'POST', body: { weights: w } })); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="mt"><p className="small muted">Not saved yet: {moved(was, w) || 'nothing is different'}</p>
    <button className="btn sm ghost" disabled={busy} onClick={go}>{busy ? 'Trying…' : 'Try it first'}</button>
    {msg ? <p className="small" role="alert">{msg}</p> : null}
    {r ? <p className="small" role="status">{!r.people ? 'Nobody was active this week, so there is nothing to compare yet.' : `For ${r.people} people active this week: ${Math.round((r.keptShare ?? 0) * 100)}% of their first ${r.top} posts stay, ${r.placesChanged} places change, and they see ${r.authorsAfter} different authors instead of ${r.authorsNow}.`}</p> : null}
  </div>;
}

const PLACE: Record<string, string> = { feed: 'Home', flicks: 'Videos' };
/** Owner 21 Dec: each surface may rank by its own weights (features.rankingProfiles; off = every surface uses the weights above) */
function Profiles({ c, module, note, surfaces, done }: { c: Cfg; module: string; note: string; surfaces: string[]; done: () => void }) {
  const { Card } = KIT;
  const [sf, setSf] = useState<string>('flicks');
  const all = ((c as any).profiles ?? {}) as Record<string, Record<string, number>>; const [p, setP] = useState<Record<string, number>>({}); const [msg, setMsg] = useState('');
  const cur = { ...(all[sf] ?? {}), ...p };
  const save = () => api('/admin/ranking/config', { method: 'PUT', body: { module, note: note || `${PLACE[sf] ?? sf}: own numbers`, changes: { profiles: { ...all, [sf]: cur } } } })
    .then(() => { setP({}); setMsg('Saved as a new version'); done(); }).catch((e: any) => setMsg(e?.message ?? 'Not saved'));
  return <Card title="Home and Videos with their own numbers" extra={<div className="row">{surfaces.map(x => <button key={x} className={'btn sm ' + (sf === x ? 'prism' : 'ghost')} aria-pressed={sf === x} onClick={() => { setSf(x); setP({}); }}>{PLACE[x] ?? codeWord(x)}</button>)}</div>}>
    <p className="muted small">A number you don't move here is the one from above. Search goes by the words people type, not by these numbers.</p> <SwitchHere k={'rankingProfiles'} />
    <table><tbody>{Object.keys(c.weights).map(k => <tr key={k}><td><b>{wName(k)}</b></td>
      <td><input type="range" min={0} max={5} step={0.1} value={cur[k] ?? c.weights[k]} onChange={e => setP({ ...p, [k]: +e.target.value })} aria-label={`${sf} ${k}`} /></td>
      <td className="num">{(cur[k] ?? c.weights[k]).toFixed(1)}{k in cur ? '' : ' (main)'}</td></tr>)}</tbody></table>
    <div className="row mt"><button className="btn sm prism" disabled={!Object.keys(p).length} onClick={save}>Save {PLACE[sf] ?? sf}</button>{msg ? <span className="small">{msg}</span> : null}</div>
  </Card>;
}
