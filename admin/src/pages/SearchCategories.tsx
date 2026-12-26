/* Top categories in the search (owner, 26 Dec 06:50), a card of Feed & Search: what decides the order, which categories come first or are hidden, more words for them, and a try.
   Numbers and rule: GET/PUT /admin/search/categories. The categories themselves are kept where they belong (shop kinds, interests, hiring …), not here. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { FIRST_MOST, SAY, finds, inOrder, moved, withFirst, withOff, withWords, wrong, type CatRow, type CatRule, type CatTest } from '../searchCats';
import { SwitchHere } from '../TurnOn';

type Got = { rule: CatRule; standard: CatRule['weights']; in: Record<string, string>; items: CatRow[]; test?: CatTest };
export function SearchCategories() {
  const { Card, Search, Pill } = KIT; const got = useApi<Got>('/admin/search/categories'); const [r, setR] = useState<CatRule | null>(null), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false);
  const [q, setQ] = useState(''), [where, setWhere] = useState(''), [most, setMost] = useState(25), [ask, setAsk] = useState(''), [test, setTest] = useState<CatTest | null>(null);
  useEffect(() => { if (got.data) setR(got.data.rule); }, [got.data]);
  if (!got.data || !r) return <Card title="Top categories"><p className="muted" role={got.error ? 'alert' : 'status'}>{got.error ?? 'Loading…'}</p></Card>;
  const d = got.data, dirty = JSON.stringify(r) !== JSON.stringify(d.rule), bad = wrong(r), rows = inOrder(d.items, r).filter(c => finds(c, q, where));
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(''); try { await f(); setMsg(done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Top categories" extra={<div className="row"><button className="btn sm prism" disabled={busy || !dirty || !!bad} onClick={() => void run(async () => { await api('/admin/search/categories', { method: 'PUT', body: r }); got.reload(); }, 'Saved successfully.')}>Save</button><button className="btn sm ghost" disabled={busy || !dirty} onClick={() => setR(d.rule)}>Discard</button></div>}>
    <p className="muted small">A search also shows the categories that fit, and the empty search page shows the popular, trending, new and top rated ones. The order comes from counted numbers, new every 15 minutes; you decide how much each number counts.</p><SwitchHere k={'searchCategories'} />
    {msg || bad ? <p className="small" role="status">{bad || msg}</p> : null}
    <div className="row wrap mt" style={{ gap: 16 }}>{SAY.map(([p, name, what]) => <label key={p} className="small" title={what}>{name} <input type="number" min={0} max={10} step={1} style={{ width: 64 }} value={r.weights[p]} aria-label={`${name}: ${what}, 0 to 10`} onChange={e => setR({ ...r, weights: { ...r.weights, [p]: Number(e.target.value) } })} /></label>)}
      <label className="small">Show from <input type="number" min={0} max={1000} style={{ width: 72 }} value={r.least} aria-label="Show a category from this many things" onChange={e => setR({ ...r, least: Number(e.target.value) })} /> things</label>
      <button className="btn sm ghost" onClick={() => setR({ ...r, weights: { ...d.standard } })}>Standard numbers</button></div>
    <div className="row wrap mt" style={{ gap: 12 }}><Search v={q} set={setQ} ph="Find a category" /><label className="small">Part <select value={where} onChange={e => setWhere(e.target.value)}><option value="">All</option>{Object.entries(d.in).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label><span className="small muted">{r.first.length} of {FIRST_MOST} first · {r.off.length} hidden</span></div>
    <table className="tbl mt"><thead><tr><th>Category</th><th>Part</th><th>There now</th><th>New this week</th><th>Searched this week</th><th>Stars</th><th>Points</th><th>More words (commas)</th><th /></tr></thead><tbody>{rows.slice(0, most).map(c => { const first = r.first.includes(c.id), off = r.off.includes(c.id);
      return <tr key={c.id}><td><b>{c.name}</b>{c.of ? <div className="small muted">{c.of}</div> : null}{first ? <Pill tone="mint">First</Pill> : off ? <Pill tone="gray">Hidden</Pill> : null}</td><td>{d.in[c.where]}</td><td>{c.n}{c.sold ? <div className="small muted">{c.sold} sold</div> : null}</td><td>{c.week}<div className="small muted">{c.before} the week before</div></td><td>{c.searched}<div className="small muted">{c.searchedBefore} the week before</div></td><td>{c.stars === null ? '—' : `${c.stars} (${c.rated})`}</td><td>{c.now}</td>
        <td><input aria-label={`More words for ${c.name}`} defaultValue={(r.words[c.id] ?? []).join(', ')} key={`${c.id} ${r.v} ${(d.rule.words[c.id] ?? []).join()}`} maxLength={400} onBlur={e => { if (e.target.value !== (r.words[c.id] ?? []).join(', ')) setR(withWords(r, c.id, e.target.value)); }} /></td>
        <td><div className="row" style={{ gap: 6 }}><button className="btn sm ghost" aria-pressed={first} aria-label={`${first ? 'No longer first' : 'Put first'}: ${c.name}`} disabled={!first && r.first.length >= FIRST_MOST} onClick={() => setR(withFirst(r, c.id))}>{first ? 'Not first' : 'First'}</button>
          {first ? <><button className="btn sm ghost" aria-label={`Up: ${c.name}`} disabled={r.first[0] === c.id} onClick={() => setR(moved(r, c.id, -1))}>Up</button><button className="btn sm ghost" aria-label={`Down: ${c.name}`} disabled={r.first[r.first.length - 1] === c.id} onClick={() => setR(moved(r, c.id, 1))}>Down</button></> : null}
          <button className="btn sm ghost" aria-pressed={off} aria-label={`${off ? 'Show' : 'Hide'}: ${c.name}`} onClick={() => setR(withOff(r, c.id))}>{off ? 'Show' : 'Hide'}</button></div></td></tr>; })}
      {!rows.length ? <tr><td colSpan={9} className="muted small">No category matches.</td></tr> : null}</tbody></table>
    {rows.length > most ? <button className="btn sm ghost mt" onClick={() => setMost(most + 25)}>Show more ({rows.length - most})</button> : null}
    <div className="row mt"><input placeholder="Try a search, e.g. shoes" aria-label="Try a search" value={ask} onChange={e => setAsk(e.target.value)} /><button className="btn sm" disabled={busy || !ask.trim() || dirty} title={dirty ? 'Save first' : undefined} onClick={() => void run(async () => setTest((await api<Got>(`/admin/search/categories?q=${encodeURIComponent(ask.trim())}`)).test ?? null), '')}>Try</button></div>
    {test ? <p className="small mt">{test.fits.length ? <><b>Fits:</b> {test.fits.map(c => `${c.name} (${c.of ?? c.in}${c.inside ? `, ${c.inside} fit` : ''})`).join(', ')}{test.related.length ? <><br /><b>Related:</b> {test.related.map(c => c.name).join(', ')}</> : null}</> : 'No category fits.'}</p> : null}</Card>;
}
