/* Lists and limits the server already follows but staff could only change through the API: blocked links in posts, sensitive search words, ad words,
   the help assistant's own answers, support reasons, and the limits of premieres and trails. Before saving, the page reads the list again: a change
   somebody else made in between is never overwritten. Cards for which the signed-in person has no permission aren't shown. */
import { useState, type ReactNode } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

function useSaved<T>(path: string, body: (v: T) => unknown) {
  const r = useApi<T>(path); const [v, setV] = useState<T | null>(null); const [from, setFrom] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const set = (n: T) => { if (v === null) setFrom(JSON.stringify(r.data)); setV(n); setMsg(''); };
  const drop = () => { setV(null); setMsg(''); r.reload(); };
  const save = async () => { if (v === null) return; setBusy(true); setMsg('');
    try { if (JSON.stringify(await api<T>(path)) !== from) { setMsg('Somebody else changed this. Copy your changes, then discard and reload.'); return; }
      await api(path, { method: 'PUT', body: body(v) }); setV(null); setMsg('Saved'); r.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return { data: v ?? r.data ?? null, changed: v !== null, set, drop, save, busy, msg, error: r.error };
}
type Saved = Pick<ReturnType<typeof useSaved>, 'changed' | 'drop' | 'save' | 'busy' | 'msg' | 'error'>;

function Box({ title, note, s, ready, problem, children }: { title: string; note: string; s: Saved; ready: boolean; problem?: string; children: ReactNode }) {
  const { Card } = KIT;
  return <Card title={title}><p className="note">{note}</p>
    {s.error ? <p role="alert">{s.error}</p> : !ready ? <p className="muted">Loading…</p> : <>{children}
      <div className="row mt"><button className="btn sm" disabled={s.busy || !s.changed || !!problem} onClick={s.save}>Save</button>{s.changed ? <button className="btn sm ghost" disabled={s.busy} onClick={s.drop}>Discard and reload</button> : null}
        {problem ? <span className="small">{problem}</span> : null}</div></>}
    {s.msg ? <p className="small" role="status">{s.msg}</p> : null}</Card>;
}
/* One entry per line. The text is kept as typed until saving, so an empty line can be typed. */
const Lines = ({ label, v, on }: { label: string; v: string[]; on: (v: string[]) => void }) => <label className="small" style={{ display: 'block' }}>{label}
  <textarea rows={6} style={{ width: '100%' }} value={v.join('\n')} onChange={e => on(e.target.value.split('\n'))} /></label>;
const clean = (v: string[]) => v.map(x => x.trim()).filter(Boolean);

function Links() { const s = useSaved<{ domains: string[] }>('/admin/post-links/blocked', v => ({ domains: clean(v.domains) }));
  return <Box title="Sites people can’t link to in posts" note="One address per line, e.g. example.com. At most 2,000." s={s} ready={!!s.data}>{s.data ? <Lines label="Addresses" v={s.data.domains} on={domains => s.set({ domains })} /> : null}</Box>; }
function Terms() { const s = useSaved<{ terms: string[] }>('/admin/search/sensitive', v => ({ terms: clean(v.terms) }));
  return <Box title="Sensitive search words" note="One word or phrase per line, up to 40 characters. Safe search hides results for them." s={s} ready={!!s.data}>{s.data ? <Lines label="Words" v={s.data.terms} on={terms => s.set({ terms })} /> : null}</Box>; }

type Ads = { blockedTerms: string[]; reviewTerms: string[]; blockedDomains: string[]; maxCapsRatio: number };
function AdWords() { const s = useSaved<Ads>('/admin/ads/brand-safety', v => ({ blockedTerms: clean(v.blockedTerms), reviewTerms: clean(v.reviewTerms), blockedDomains: clean(v.blockedDomains), maxCapsRatio: v.maxCapsRatio })); const d = s.data;
  return <Box title="Words in ads" note="One per line, at most 500 in each list." s={s} ready={!!d}>{d ? <><Lines label="Refused" v={d.blockedTerms} on={x => s.set({ ...d, blockedTerms: x })} /><Lines label="Checked by staff first" v={d.reviewTerms} on={x => s.set({ ...d, reviewTerms: x })} />
    <Lines label="Sites ads can’t lead to" v={d.blockedDomains} on={x => s.set({ ...d, blockedDomains: x })} />
    <label className="small">Most capital letters allowed in an ad’s text (%) <input type="number" min={20} max={100} value={Math.round(d.maxCapsRatio * 100)} onChange={e => s.set({ ...d, maxCapsRatio: Math.min(100, Math.max(20, Number(e.target.value) || 60)) / 100 })} /></label></> : null}</Box>; }

type Faq = { keywords: string[]; answer: string; route: string | null; label: string | null; on: boolean };
function Answers() { const s = useSaved<{ items: Faq[] }>('/admin/assistant/faq', v => ({ items: v.items.map(i => ({ ...i, keywords: clean(i.keywords), answer: i.answer.trim() })) })); const d = s.data;
  const put = (n: number, x: Partial<Faq>) => d && s.set({ items: d.items.map((i, k) => (k === n ? { ...i, ...x } : i)) });
  const bad = d?.items.some(i => !clean(i.keywords).length || clean(i.keywords).length > 20 || !i.answer.trim()) ? 'Every answer needs 1 to 20 keywords and a text.' : undefined;
  return <Box title="The help assistant’s own answers" note="A question with one of the keywords gets this answer. The first match wins." s={s} ready={!!d} problem={bad}>{d ? <>{d.items.map((i, n) => <div key={n} className="mt"><div className="row">
    <input aria-label={`Keywords of answer ${n + 1}`} placeholder="Keywords, with commas" value={i.keywords.join(',')} onChange={e => put(n, { keywords: e.target.value.split(',') })} />
    <label className="small"><input type="checkbox" checked={i.on} onChange={e => put(n, { on: e.target.checked })} /> In use</label><button className="btn sm ghost" onClick={() => s.set({ items: d.items.filter((_, k) => k !== n) })}>Remove</button></div>
    <textarea aria-label={`Text of answer ${n + 1}`} rows={2} maxLength={1000} style={{ width: '100%' }} value={i.answer} onChange={e => put(n, { answer: e.target.value })} /></div>)}
    <button className="btn sm ghost" disabled={d.items.length >= 200} onClick={() => s.set({ items: [...d.items, { keywords: [], answer: '', route: null, label: null, on: true }] })}>Add an answer</button></> : null}</Box>; }
function Assistant() { const s = useSaved<{ enabled: boolean; retentionDays: number }>('/admin/assistant/settings', v => ({ enabled: v.enabled, retentionDays: v.retentionDays })); const d = s.data;
  return <Box title="Help assistant" note="It answers only from help texts written by staff." s={s} ready={!!d}>{d ? <div className="row"><label className="small"><input type="checkbox" checked={d.enabled} onChange={e => s.set({ ...d, enabled: e.target.checked })} /> On</label>
    <label className="small">Keep conversations for (days) <input type="number" min={1} max={365} value={d.retentionDays} onChange={e => s.set({ ...d, retentionDays: Math.min(365, Math.max(1, Math.round(Number(e.target.value)) || 1)) })} /></label></div> : null}</Box>; }

type Reason = { id: string; label: string; labels: Record<string, string>; on: boolean };
function Reasons() { const s = useSaved<Reason[]>('/admin/support/reasons', v => v.map(i => ({ ...i, label: i.label.trim() }))); const d = s.data;
  const put = (n: number, x: Partial<Reason>) => d && s.set(d.map((i, k) => (k === n ? { ...i, ...x } : i)));
  const bad = d?.some(i => !/^[a-z0-9_-]{2,32}$/.test(i.id) || i.label.trim().length < 2) ? 'Ids: 2 to 32 small letters, digits, _ or -. Every reason needs a name.' : d && new Set(d.map(i => i.id)).size !== d.length ? 'Two reasons have the same id.' : undefined;
  return <Box title="Reasons people can pick when they ask for help" note="Switch a reason off instead of removing it when old tickets use it." s={s} ready={!!d} problem={bad}>{d ? <>{d.map((i, n) => <div key={n} className="row"><input aria-label={`Id of reason ${n + 1}`} placeholder="id" maxLength={32} value={i.id} onChange={e => put(n, { id: e.target.value })} />
    <input aria-label={`Name of reason ${n + 1}`} placeholder="Name" maxLength={60} value={i.label} onChange={e => put(n, { label: e.target.value })} /><label className="small"><input type="checkbox" checked={i.on} onChange={e => put(n, { on: e.target.checked })} /> In use</label>
    <button className="btn sm ghost" onClick={() => s.set(d.filter((_, k) => k !== n))}>Remove</button></div>)}<button className="btn sm ghost" disabled={d.length >= 100} onClick={() => s.set([...d, { id: '', label: '', labels: {}, on: true }])}>Add a reason</button></> : null}</Box>; }

const LIMITS: [string, string, number, number][] = [['maxLive', 'Premieres at the same time', 1, 100], ['maxViewers', 'Viewers in one premiere', 2, 100000], ['minLeadMin', 'Planned at least this many minutes ahead', 0, 1440], ['maxAheadDays', 'Planned at most this many days ahead', 1, 90],
  ['chatMaxLen', 'Letters in one chat message', 20, 500], ['chatEverySec', 'Seconds between two messages of one person', 0, 300]];
function Premieres() { const s = useSaved<Record<string, number>>('/admin/glow/premiere', v => Object.fromEntries(LIMITS.map(([k]) => [k, v[k]]))); const d = s.data; const bad = d && LIMITS.find(([k, , lo, hi]) => !Number.isInteger(d[k]) || d[k] < lo || d[k] > hi);
  return <Box title="Premieres" note="Limits for videos people watch together at a set time." s={s} ready={!!d} problem={bad ? `${bad[1]}: ${bad[2]} to ${bad[3]}.` : undefined}>{d ? LIMITS.map(([k, l, lo, hi]) => <label key={k} className="small" style={{ display: 'block' }}>{l} <input type="number" min={lo} max={hi} value={d[k]} onChange={e => s.set({ ...d, [k]: Number(e.target.value) })} /></label>) : null}</Box>; }
type Trail = { minItems: number; maxItems: number; completeRule: 'all' | 'percent'; percent: number; skillCategories: string[] };
function Trails() { const s = useSaved<Trail>('/admin/glow/trails', v => ({ minItems: v.minItems, maxItems: v.maxItems, completeRule: v.completeRule, percent: v.percent, skillCategories: clean(v.skillCategories) })); const d = s.data;
  const bad = !d ? undefined : !(1 <= d.minItems && d.minItems <= d.maxItems && d.maxItems <= 200) ? 'Posts in a trail: from 1 to 200.' : !(d.percent >= 10 && d.percent <= 100) ? 'Percent: 10 to 100.' : !clean(d.skillCategories).length || clean(d.skillCategories).length > 40 || d.skillCategories.some(x => x.trim().length > 30) ? '1 to 40 skills, each up to 30 letters.' : undefined;
  const num = (k: 'minItems' | 'maxItems' | 'percent', l: string) => d ? <label className="small">{l} <input type="number" value={d[k]} onChange={e => s.set({ ...d, [k]: Math.round(Number(e.target.value)) || 0 })} /></label> : null;
  return <Box title="Trails" note="Posts people follow in order." s={s} ready={!!d} problem={bad}>{d ? <><div className="row">{num('minItems', 'Fewest posts')}{num('maxItems', 'Most posts')}<label className="small">Finished after <select value={d.completeRule} onChange={e => s.set({ ...d, completeRule: e.target.value as 'all' })}><option value="all">every post</option><option value="percent">a part of them</option></select></label>
    {d.completeRule === 'percent' ? num('percent', 'Percent') : null}</div><Lines label="Skills" v={d.skillCategories} on={x => s.set({ ...d, skillCategories: x })} /></> : null}</Box>; }

const CARDS: [string, () => ReactNode][] = [['content', Links], ['content', Terms], ['moderation', AdWords], ['content', Assistant], ['content', Answers], ['support', Reasons], ['config', Premieres], ['config', Trails]];
export function WordRules() { const p = useApi<{ perms: string[] }>('/admin/me/permissions');
  if (p.error) return <p role="alert">{p.error}</p>;
  if (!p.data) return <p className="muted">Loading…</p>;
  const mine = CARDS.filter(([k]) => p.data!.perms.includes(`${k}.read`));
  return <div className="grid">{mine.length ? mine.map(([, C], i) => <C key={i} />) : <p className="muted">You have no access to these lists.</p>}</div>; }
