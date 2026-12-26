/* Magic Edit (owner, 13 Dec; features.magicEdit and one switch per tool, all OFF): where each tool works, how many a day, who may buy more, one person's
   own limit, and the fonts. The main switches stay in the Feature Center and the amounts in the price book; nothing is kept twice. */
import { Many, Pick, PickAll } from './BulkBar';
import { useCallback, useEffect, useRef, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { MAGIC_TEXT, PLACES, lineText, ownLimit, perDayOk, toolsBody, type MagicData } from '../magicAdmin';
import { codeWord } from '../plainWords';

type Styles = { items: { id: string; name: string; kind: string; on: boolean }[]; ownMax: number };
type Font = { id: string; name: string; by: string };
type Person = { handle: string; free: boolean; perDay: number | null; usedToday: Record<string, number>; extraThisMonth: number };

export function MagicAdmin() {
  const gone = useRef(new Set<string>());
  const { Card, Pill, Toggle } = KIT;
  const [d, setD] = useState<MagicData | null>(null); const [dirty, setDirty] = useState<Set<string>>(new Set()); const [st, setSt] = useState<Styles | null>(null); const [fonts, setFonts] = useState<Font[]>([]);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [who, setWho] = useState(''); const [p, setP] = useState<Person | null>(null); const [free, setFree] = useState(false); const [day, setDay] = useState(''); const [why, setWhy] = useState('');
  const load = useCallback(async () => { try { setD(await api<MagicData>('/admin/magic-edit')); setDirty(new Set()); setSt(await api<Styles>('/admin/text-styles')); setFonts((await api<{ items: Font[] }>('/admin/text-styles/fonts')).items); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]); const plans = useApi<{ id: string; name: string }[]>('/admin/money/plans');
  const run = async (f: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await f(); setMsg(ok); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (!d) return <Card title="Magic Edit"><p className="muted">{msg ?? 'Loading…'}</p></Card>;
  const set = (k: string, v: object) => { setD({ ...d, tools: { ...d.tools, [k]: { ...d.tools[k], ...v } } }); setDirty(x => new Set(x).add(k)); };
  const save = () => { if ([...dirty].some(k => !perDayOk(d.tools[k].perDay))) { setMsg('Per day: a whole number from 0 to 1000'); return; }
    run(async () => { setD(await api<MagicData>('/admin/magic-edit', { method: 'PUT', body: { tools: toolsBody(d.tools, dirty) } })); setDirty(new Set()); }, 'Saved successfully.'); };
  const sell = (plan: string, line: string) => run(async () => { const r = await api<MagicData>('/admin/magic-edit', { method: 'PUT', body: { sell: { ...d.sell, [plan]: line } } }); setD(x => x && { ...x, sell: r.sell }); }, 'Saved successfully.');
  const planName = (id: string) => plans.data?.find(p => p.id === id)?.name ?? id;
  const styles = (b: object) => run(async () => setSt(await api<Styles>('/admin/text-styles', { method: 'PUT', body: b })), 'Saved successfully.');
  const path = () => `/admin/magic-edit/people/${encodeURIComponent(who.trim().replace(/^@/, ''))}`;
  const show = (x: Person) => { setP(x); setFree(x.free); setDay(x.perDay == null ? '' : String(x.perDay)); setWhy(''); };
  const savePerson = () => { const perDay = ownLimit(day); if (perDay === undefined) { setMsg('Own daily limit: 0 to 1000, or empty'); return; }
    run(async () => show(await api<Person>(`/admin/magic-edit/people/${encodeURIComponent(p!.handle.replace(/^@/, ''))}`, { method: 'PUT', body: { free, perDay, reason: why.trim() } })), 'Saved successfully.'); };
  const removeFont = async (f: Font) => { if (await sure(`Remove the font “${f.name}”? Words that use it are shown in the usual font.`)) run(async () => { await api(`/admin/text-styles/fonts/${f.id}`, { method: 'DELETE' }); setFonts(l => l.filter(x => x.id !== f.id)); }, 'Font removed'); };
  return <>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Magic Edit: where each tool works" extra={<Pill tone={d.on ? 'mint' : 'gray'}>{d.on ? 'main switch ON' : 'main switch OFF'}</Pill>}>
      <p className="muted small">Each tool also has its own switch in the Feature Center, where you can open it for one plan or one person. Admins always use Magic Edit free and without a limit. Saved ad pictures show on the website only while Studio creatives is on.</p>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Tool</th><th>Switch</th>{PLACES.map(([k, n]) => <th key={k}>{n}</th>)}<th>Per person, per day</th></tr></thead><tbody>
        {Object.entries(d.tools).map(([k, t]) => { const name = MAGIC_TEXT[k] ?? k; return <tr key={k}><td>{name}</td><td>{!t.ready ? <Pill tone="amber">needs a paid AI server</Pill> : <Pill tone={t.on ? 'mint' : 'gray'}>{t.on ? 'ON' : 'OFF'}</Pill>}</td>
          {PLACES.map(([f]) => <td key={f}>{f === 'videos' && !t.canVideo ? '-' : <Toggle label={`${name}: ${f}`} on={t[f]} disabled={busy} onClick={() => set(k, { [f]: !t[f] })} />}</td>)}
          <td>{t.counted ? <input aria-label={`${name}: per day`} type="number" min={0} max={1000} value={t.perDay} onChange={e => set(k, { perDay: Number(e.target.value) })} /> : 'no count'}</td></tr>; })}
      </tbody></table></div><button className="btn sm mt" disabled={busy || !dirty.size} onClick={save}>Save tools</button></Card>
    <Card title="Magic Edit: more than the daily limit">
      <p className="muted small">Choose which price each plan pays for extra edits. Amounts are set under All prices and published by a second person. While a price is OFF, people simply wait until the next day.</p>
      <table className="tbl"><tbody>{d.plans.map(x => <tr key={x}><td>{planName(x)}</td><td><select aria-label={`Price for plan ${planName(x)}`} disabled={busy} value={d.sell[x] ?? ''} onChange={e => sell(x, e.target.value)}><option value="">Can’t buy more</option>{d.lines.filter(l => l.id !== 'ads').map(l => <option key={l.id} value={l.id}>Price {l.id.toUpperCase()} ({lineText(l)})</option>)}</select></td></tr>)}
        {d.lines.filter(l => l.id === 'ads').map(l => <tr key="ads"><td>Businesses, ad pictures</td><td>{lineText(l)}</td></tr>)}</tbody></table></Card>
    <Card title="Magic Edit: one person">
      <div className="row"><input aria-label="Person’s @ID" placeholder="@ID" value={who} onChange={e => setWho(e.target.value)} /><button className="btn sm" disabled={busy || !who.trim()} onClick={() => run(async () => show(await api<Person>(path())), 'Found')}>Find</button></div>
      {p ? <><p className="small">{p.handle}: {Object.entries(p.usedToday).map(([k, n]) => `${MAGIC_TEXT[k] ?? k} ${n}`).join(', ') || 'nothing used'} today, {p.extraThisMonth} extra this month</p>
        <p>Free and without a limit <Toggle label="Free and without a limit" on={free} onClick={() => setFree(!free)} /></p>
        <input aria-label="Own daily limit" type="number" min={0} max={1000} placeholder="Own daily limit (empty = usual)" value={day} onChange={e => setDay(e.target.value)} /> <input aria-label="Reason" placeholder="Reason" maxLength={200} value={why} onChange={e => setWhy(e.target.value)} />
        <button className="btn sm" disabled={busy || why.trim().length < 3} onClick={savePerson}>Save</button></> : null}</Card>
    {st ? <Card title="Fonts and text styles">
      <Many ids={st.items.map(x => x.id)} name={id => st.items.find(x => x.id === id)?.name ?? id} done={() => undefined} acts={([['on', 'Switch on'], ['off', 'Switch off']] as const).map(([k, n]) => ({ key: k, name: n, plain: true, no: (id: string) => st.items.find(x => x.id === id)?.on === (k === 'on') ? 'Already so' : null,
        many: async ids => { setSt(await api<Styles>('/admin/text-styles', { method: 'PUT', body: { off: st.items.filter(x => (ids.includes(x.id) ? k === 'off' : !x.on)).map(x => x.id) } })); return { done: ids }; } }))}>{pk => <table className="tbl"><tbody>{st.items.map(x => <tr key={x.id}><Pick p={pk} id={x.id} name={x.name} /><td>{x.name}</td><td>{codeWord(x.kind)}</td><td><Toggle label={`${x.name} ${x.kind}`} on={x.on} disabled={busy} onClick={() => styles({ off: st.items.filter(y => (y.id === x.id ? x.on : !y.on)).map(y => y.id) })} /></td></tr>)}</tbody></table>}</Many>
      <p className="small">Fonts a person may add: <select aria-label="Fonts a person may add" disabled={busy} value={st.ownMax} onChange={e => styles({ ownMax: Number(e.target.value) })}>{[...new Set([0, 1, 3, 5, 10, 20, 50, st.ownMax])].sort((a, b) => a - b).map(n => <option key={n} value={n}>{codeWord(n)}</option>)}</select></p>
      {fonts.length ? <Many ids={fonts.map(x => x.id)} name={id => fonts.find(x => x.id === id)?.name ?? id} done={() => setFonts(l => l.filter(x => !gone.current.has(x.id)))} acts={[{ key: 'del', name: 'Remove', danger: true, plain: true, note: 'Words that use them are shown in the usual font.', each: async id => { await api(`/admin/text-styles/fonts/${id}`, { method: 'DELETE' }); gone.current.add(id); } }]}>{pk => <table className="tbl"><thead><tr><PickAll p={pk} /><th>Font people added</th><th>By</th><th></th></tr></thead><tbody>{fonts.map(f => <tr key={f.id}><Pick p={pk} id={f.id} name={f.name} /><td>{f.name}</td><td>{f.by}</td><td><button className="btn sm ghost" disabled={busy} onClick={() => removeFont(f)}>Remove</button></td></tr>)}</tbody></table>}</Many> : <p className="muted small">Nobody has added a font yet.</p>}</Card> : null}
  </>;
}
