/* Page 99, business part (26 Dec 2026; all switches OFF): what the extra parts of linked apps wait for, picture and area rules of ads, the draft for other ad services, and places for our own speech and translation programs.
   Every change asks for a reason or is in the activity record; nothing here sends an ad or fetches a file. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off, SwitchHere } from '../TurnOn';
import { useSave } from './OtherApps';

// ---------------------------------------------------------------- Other apps
type More = { parts: { key: string; on: boolean; apps: { id: string; name: string; keys: boolean; on: boolean; right: string }[] }[]; say: string };
const PART: Record<string, string> = { crossAccounts: 'Several accounts of one app', crossNumbers: 'Numbers', crossRivals: 'Compare with other accounts', crossHide: 'Hide a comment', crossMentions: 'Who named me' };
export function CrossMoreCard() {
  const { Card, Pill } = KIT; const q = useApi<More>('/admin/cross/more');
  return <Card title="More for linked apps"><p className="muted">{q.data?.say ?? 'What each part waits for.'} How many accounts of one app: User app settings.</p>{q.error ? <Off r={q} /> : !q.data ? <p className="muted" role="status">Loading…</p> : q.data.parts.map(p => <div key={p.key} className="mt"><b>{PART[p.key] ?? p.key}</b><SwitchHere k={p.key} />
    {p.apps.length ? <table className="tbl"><thead><tr><th>App</th><th>Our keys</th><th>Right its review must give</th></tr></thead><tbody>{p.apps.map(a => <tr key={a.id}><td>{a.name}</td><td><Pill tone={a.keys ? 'mint' : 'amber'}>{a.keys ? 'Saved' : 'Waits for the keys'}</Pill></td><td><code>{a.right}</code></td></tr>)}</tbody></table> : <p className="small muted">Needs nothing more than the app itself.</p>}</div>)}</Card>;
}

// ---------------------------------------------------------------- Lists and limits
type Area = { category: string; words: string[]; states: string[]; level: 'block' | 'review'; why: string };
type Place = { on: boolean; rules: { minSide: number; readWords: boolean; areas: Area[] }; categories: string[]; states: { id: string; name: string }[]; reads: string[]; say: string };
const commas = (t: string) => t.split(',').map(x => x.trim()).filter(Boolean);
export function AdPlaceRules() {
  const { Card } = KIT; const q = useApi<Place>('/admin/ads/place-rules'); const [f, setF] = useState<(Omit<Place['rules'], 'areas'> & { areas: (Omit<Area, 'words'> & { words: string })[] }) | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); });
  const v = f ?? (q.data ? { ...q.data.rules, areas: q.data.rules.areas.map(a => ({ ...a, words: a.words.join(', ') })) } : null); const put = (n: number, x: object) => v && setF({ ...v, areas: v.areas.map((a, i) => i === n ? { ...a, ...x } : a) });
  const bad = v?.areas.some(a => (!a.category && !commas(a.words).length) || !a.states.length || a.why.trim().length < 5) ? 'Every area rule needs a kind of ad or words, a state, and a reason of 5 letters.' : null;
  return <Card title="Pictures and areas of ads"><p className="muted">{q.data?.say ?? 'Rules for the pictures of ads and where they run.'} Words refused in ads (above) are looked for in pictures too.</p><SwitchHere k="adsPictureArea" />
    {q.error ? <Off r={q} /> : !v || !q.data ? <p className="muted" role="status">Loading…</p> : <><p className="small">{q.data.reads.length ? `Words in pictures can be read here: ${q.data.reads.join(', ')}.` : 'The program that reads words in pictures is not on this server. Staff look at every picture.'}</p>
      <label className="small">Shortest side of a picture (points) <input type="number" min={100} max={2000} value={v.minSide} disabled={busy} onChange={e => setF({ ...v, minSide: Number(e.target.value) })} /></label> <label className="small"><input type="checkbox" checked={v.readWords} disabled={busy} onChange={e => setF({ ...v, readWords: e.target.checked })} /> Read the words in pictures</label>
      {v.areas.map((a, n) => <fieldset key={n} className="mt"><legend className="small">Area rule {n + 1}</legend><div className="grid" style={{ gap: 8 }}>
        <label>Kind of ad<select value={a.category} disabled={busy} onChange={e => put(n, { category: e.target.value })}><option value="">Any, by the words below</option>{q.data!.categories.map(c => <option key={c} value={c}>{c.replace(/_/g, ' ')}</option>)}</select></label>
        <label>Or words, with commas<input value={a.words} disabled={busy} onChange={e => put(n, { words: e.target.value })} /></label>
        <label>States (hold Ctrl or Cmd for more)<select multiple size={5} value={a.states} disabled={busy} onChange={e => put(n, { states: [...e.target.selectedOptions].map(o => o.value) })}>{q.data!.states.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label>What happens<select value={a.level} disabled={busy} onChange={e => put(n, { level: e.target.value })}><option value="review">Staff look at it</option><option value="block">Can’t be sent</option></select></label>
        <label>Why (the business reads this)<input value={a.why} maxLength={160} disabled={busy} onChange={e => put(n, { why: e.target.value })} /></label></div><button className="btn sm ghost" disabled={busy} onClick={() => setF({ ...v, areas: v.areas.filter((_, i) => i !== n) })}>Remove rule {n + 1}</button></fieldset>)}
      {say}{bad ? <p className="small">{bad}</p> : null}<div className="row mt"><button className="btn sm ghost" disabled={busy || v.areas.length >= 100} onClick={() => setF({ ...v, areas: [...v.areas, { category: '', words: '', states: [], level: 'review', why: '' }] })}>Add an area rule</button>
        <button className="btn sm" disabled={busy || !f || !!bad} onClick={() => void save('Change the picture and area rules of ads.', reason => api('/admin/ads/place-rules', { method: 'PUT', body: { minSide: v.minSide, readWords: v.readWords, areas: v.areas.map(a => ({ ...a, words: commas(a.words) })), reason } }))}>Save</button>{f ? <button className="btn sm ghost" disabled={busy} onClick={() => setF(null)}>Discard</button> : null}</div></>}</Card>;
}

// ---------------------------------------------------------------- Free ads page
export function OutsideDrafts() {
  const { Card } = KIT; const q = useApi<{ draftOn: boolean; drafts: { id: string; name: string; waits: string[] }[] }>('/admin/ads/outside');
  return <Card title="Ads in other apps: only a draft"><p className="muted">A business sees how its campaign would look there and what does not fit. LoopVib can’t send it and can’t pay: that part is not built. Before it can be, these are needed.</p><SwitchHere k="adsOutsideDraft" />{q.error ? <Off r={q} /> : q.data?.drafts.map(d => <details key={d.id}><summary>{d.name}</summary><ul>{d.waits.map(w => <li key={w}>{w}</li>)}</ul></details>)}</Card>;
}

// ---------------------------------------------------------------- Languages page
type Spot = { id: string; switch: string; on: boolean; name: string; licence: string; source: string; says: string[]; does: string; url: string; langs: string[]; at: number | null; waits: string[]; state: string };
export function OwnPlaces() {
  const { Card } = KIT; const q = useApi<{ places: Spot[]; say: string }>('/admin/places');
  return <Card title="Places for free Indian language programs"><p className="muted">{q.data?.say ?? 'Programs on a machine of our own.'}</p>{q.error ? <Off r={q} /> : !q.data ? <p className="muted" role="status">Loading…</p> : q.data.places.map(p => <SpotRow key={p.id} p={p} done={q.reload} />)}</Card>;
}
function SpotRow({ p, done }: { p: Spot; done: () => void }) {
  const { Pill } = KIT; const [url, setUrl] = useState<string | null>(null); const [busy, setBusy] = useState(false), [msg, setMsg] = useState(''); const now = url ?? p.url;
  const go = async (f: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await f()); done(); } catch (e) { setMsg(`Not done. ${(e as Error).message}`); } finally { setBusy(false); } };
  return <div className="mt" style={{ borderTop: '1px solid var(--line)', paddingTop: 12 }}><div className="row"><b>{p.name}</b> <Pill tone={p.state === 'Works' ? 'mint' : 'amber'}>{p.state}</Pill></div><p className="small">{p.does}</p><SwitchHere k={p.switch} />
    <p className="small">Licence: {p.licence}. <a href={p.source} target="_blank" rel="noreferrer">Where it comes from</a>. It says it knows {p.says.length} languages{p.langs.length ? `; our machine answered with ${p.langs.length}: ${p.langs.join(', ')}` : ''}.</p>
    {p.waits.length ? <ul className="small">{p.waits.map(w => <li key={w}>Waits for: {w}</li>)}</ul> : null}
    <label>Address of our machine<input value={now} maxLength={200} disabled={busy} placeholder="http://voices:9000" onChange={e => setUrl(e.target.value)} /></label>
    <div className="row mt"><button className="btn sm" disabled={busy || url === null || url === p.url} onClick={() => void go(async () => { await api(`/admin/places/${p.id}`, { method: 'PUT', body: { url: now.trim() } }); setUrl(null); return 'Saved. Press Check now.'; })}>Save</button>
      <button className="btn sm ghost" disabled={busy || !p.url || url !== null && url !== p.url} onClick={() => void go(async () => (await api<{ answered: boolean }>(`/admin/places/${p.id}/check`, { method: 'POST' })).answered ? 'It answered.' : 'No answer from it.')}>{busy ? 'Wait…' : 'Check now'}</button></div>{msg ? <p role="status" className="small">{msg}</p> : null}</div>;
}
