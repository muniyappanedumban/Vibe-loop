/* What RAJI answers by itself about LoopVib, its maker and the other apps, and where its help button and tips show (vibeloop4, 26 Dec: the server had both, no page did).
   GET/PUT /admin/raji, POST /admin/raji/check-links (rji_zero.py); GET/PUT /admin/rji/everywhere (rji_agent.py). The texts are the owner's own words, never written by a model. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { SwitchHere } from '../TurnOn';
import { dayOf, list, msOf, ready, rowsProblem, typed, type Col, type Typed } from '../rows';
import { Got } from './Figures';
import { RowsEdit } from './RowsEdit';
import { useRun } from './SmallCards';

type Card = { id: string; name: string; line: string; play: string; appStore: string; hidden: boolean };
type Facts = { questionsPerDay: number; linkCheck: boolean; makers: boolean; shown: { facts: Record<string, string> }; all: Card[]; links: Record<string, { fails: number; at: number }> };
const ASKED: Record<string, string> = { maker: 'Who made this app?', founder: 'Who is the founder?', founderMore: 'Tell me more about the founder', company: 'What is the company?', personal: 'The founder’s private details (always refused)', ride: 'About the ride app', products: 'The other apps' };
const APP_STORE = /^(https:\/\/apps\.apple\.com\/\S+)?$/; const PLAY = /^[A-Za-z0-9_.]*$/;

/** The server keeps a card as it was sent last, so every field goes each time: hiding one never loses its words. */
const sent = (c: Card) => ({ name: c.name.trim(), line: c.line.trim(), play: c.play, appStore: c.appStore, hidden: c.hidden });

export function RajiFacts() {
  const { Card, Pill } = KIT; const r = useApi<Facts>('/admin/raji'); const { busy, run, said } = useRun(r.reload); const [facts, setFacts] = useState<Record<string, string>>({}); const [cards, setCards] = useState<Card[]>([]); const [n, setN] = useState('');
  useEffect(() => { if (r.data) { setFacts(r.data.shown.facts); setCards(r.data.all); setN(String(r.data.questionsPerDay)); } }, [r.data]);
  const put = (body: object, done = 'Saved successfully.') => run(async () => { await api('/admin/raji', { method: 'PUT', body }); return done; });
  const card = (id: string, x: Partial<Card>) => setCards(cards.map(c => (c.id === id ? { ...c, ...x } : c)));
  const bad = cards.find(c => !APP_STORE.test(c.appStore) || !PLAY.test(c.play)); const q = Number(n); const okQ = n.trim() !== '' && Number.isInteger(q) && q >= 0 && q <= 1000;
  return <Card title="What RAJI says about LoopVib and its maker">{said}<p className="note">RAJI says these words only when somebody asks. The support address comes from Company and legal.</p><SwitchHere k="raji01" />
    <Got r={r}>{d => <>
      <div className="row"><label className="small">Free questions a day for each person <input inputMode="numeric" style={{ width: 80 }} value={n} onChange={e => setN(e.target.value)} /></label><button className="btn sm" disabled={busy || !okQ || q === d.questionsPerDay} onClick={() => put({ questionsPerDay: q })}>Save</button>
        <button className="btn sm ghost" disabled={busy} onClick={() => put({ makers: !d.makers }, d.makers ? 'RAJI doesn’t answer who made the app now' : 'RAJI answers who made the app')}>{d.makers ? 'Stop answering who made it' : 'Answer who made it'}</button></div>
      <h4>The answers</h4>{Object.keys(facts).map(k => <label key={k} className="small" style={{ display: 'block' }}>{ASKED[k] ?? k}<textarea rows={2} maxLength={400} value={facts[k]} onChange={e => setFacts({ ...facts, [k]: e.target.value })} /></label>)}
      <button className="btn sm" disabled={busy || !Object.keys(facts).some(k => facts[k] !== d.shown.facts[k])} onClick={() => put({ facts: Object.fromEntries(Object.entries(facts).filter(([k, v]) => v !== d.shown.facts[k])) })}>Save the answers</button>
      <h4>Our other apps</h4><div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Name</th><th>One line about it</th><th>Android app id</th><th>iPhone app link</th><th /></tr></thead><tbody>{cards.map(c => { const down = ['googlePlay', 'appStore'].filter(s => (d.links[`${c.id}:${s}`]?.fails ?? 0) >= 2);
        return <tr key={c.id}><td><input aria-label={`Name of ${c.id}`} maxLength={60} value={c.name} onChange={e => card(c.id, { name: e.target.value })} /></td><td><input aria-label={`Line of ${c.name}`} maxLength={120} style={{ width: 240 }} value={c.line} onChange={e => card(c.id, { line: e.target.value })} /></td>
          <td><input aria-label={`Android app id of ${c.name}`} maxLength={120} value={c.play} onChange={e => card(c.id, { play: e.target.value.trim() })} /></td><td><input aria-label={`iPhone app link of ${c.name}`} maxLength={200} style={{ width: 240 }} value={c.appStore} onChange={e => card(c.id, { appStore: e.target.value.trim() })} /></td>
          <td className="r">{down.length ? <Pill tone="red">a store page is gone</Pill> : null} <button className="btn sm ghost" disabled={busy} onClick={() => put({ cards: { [c.id]: sent({ ...(d.all.find(x => x.id === c.id) ?? c), hidden: !c.hidden }) } }, c.hidden ? 'Shown again' : 'Hidden')}>{c.hidden ? 'Show' : 'Hide'}</button></td></tr>; })}</tbody></table></div>
      <div className="row mt"><button className="btn sm" disabled={busy || !!bad} onClick={() => put({ cards: Object.fromEntries(cards.map(c => [c.id, sent(c)])) })}>Save the apps</button>{bad ? <span className="small muted">{bad.name}: an iPhone app link starts with https://apps.apple.com/, a Android app id looks like com.name.app</span> : null}
        <button className="btn sm ghost" disabled={busy} onClick={() => put({ linkCheck: !d.linkCheck }, d.linkCheck ? 'The links aren’t looked at any more' : 'The links are looked at a few times a day')}>{d.linkCheck ? 'Stop looking at the links' : 'Look at the links by itself'}</button>
        {d.linkCheck ? <button className="btn sm ghost" disabled={busy} onClick={() => run(async () => { const x = await api<{ links: Record<string, { fails: number }> }>('/admin/raji/check-links', { method: 'POST' }); const g = Object.values(x.links).filter(l => l.fails > 0).length; return g ? `${g} store pages did not answer` : 'Every store page answers'; })}>Look now</button> : null}</div></>}</Got></Card>;
}

type Tip = { id: string; title: string; text: string; route?: string | null; on: boolean; from: number }; type Where = { places: Record<string, boolean>; tips: Tip[] };
const TIP: Col[] = [{ k: 'title', label: 'Title', least: 2, most: 60 }, { k: 'text', label: 'The tip', least: 2, most: 200, width: 320 }, { k: 'route', label: 'Opens the page', need: false, most: 40, place: 'Settings' }, { k: 'from', label: 'From', kind: 'day', need: false }, { k: 'on', label: 'On', kind: 'yes' }];
const NAME = /^[A-Za-z][A-Za-z0-9]*$/;
export function RajiPlaces() {
  const { Card } = KIT; const r = useApi<Where>('/admin/rji/everywhere'); const { busy, run, said } = useRun(r.reload); const [off, setOff] = useState(''); const [t, setT] = useState<Typed[]>([]);
  useEffect(() => { if (r.data) { setOff(Object.entries(r.data.places).filter(([, v]) => v === false).map(([k]) => k).join(', ')); setT(r.data.tips.map(x => ({ ...typed({ ...x, from: dayOf(x.from) }, TIP), id: x.id }))); } }, [r.data]);
  const wrong = [...list(off), ...t.map(x => String(x.route)).filter(Boolean)].find(x => !NAME.test(x)); const stop = rowsProblem(t, TIP, 50) || (wrong ? `“${wrong}” isn’t the name of a page: letters and digits only.` : '');
  const save = () => run(async () => { const ids = t.map(x => String(x.id ?? '')).filter(Boolean);
    const tips = t.map(x => { const v = ready(x, TIP); let id = String(x.id ?? ''); if (!id) { const b = String(v.title).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 30) || 'tip'; id = b; for (let i = 2; ids.includes(id); i++) id = `${b}-${i}`; ids.push(id); }
      return { id, title: v.title, text: v.text, route: v.route || null, on: v.on, from: v.from ? msOf(String(v.from)) : 0 }; });
    await api('/admin/rji/everywhere', { method: 'PUT', body: { places: Object.fromEntries(list(off).map(x => [x, false])), tips } }); return 'Saved successfully.'; });
  return <Card title="Where RAJI’s help button and tips show">{said}<p className="note">One tip a day at most for a person, and never the same one twice. A person can turn the tips off.</p><SwitchHere k="rjiEverywhere" />
    <Got r={r}>{() => <><label className="small" style={{ display: 'block' }}>No help button on these pages (names of pages, with commas)<input value={off} placeholder="SignIn, Payments" onChange={e => setOff(e.target.value)} /></label>
      <h4>Tips</h4><RowsEdit rows={t} cols={TIP} set={setT} name="a tip" start={{ title: '', text: '', route: '', from: '', on: true }} can most={50} />
      <div className="row mt"><button className="btn sm" disabled={busy || !!stop} onClick={save}>Save</button>{stop ? <span className="small muted">{stop}</span> : null}</div></>}</Got></Card>;
}
