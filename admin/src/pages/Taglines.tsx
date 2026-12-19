/* Taglines (owner 19 Dec; backend/app/app_taglines.py, switch taglines OFF). Each place: on/off and up to 5 lines in English, Tamil
   and Hindi (Tamil and Hindi fall back to English). Rotate: the first line always, a new one each day, or a new one each time the app opens.
   "Back to the old lines" clears every change. No emoji. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, loadError } from '../api';
import { sure } from '../Ask';

type Place = { on: boolean; lines: Record<string, string[]> };
type Data = { rotate: string; places: Record<string, Place>; default: Record<string, string[]> };
const LANG: Record<string, string> = { en: 'English', ta: 'Tamil', hi: 'Hindi' };
const ROT: Record<string, string> = { off: 'Always the first line', daily: 'A new line each day', open: 'A new line each time the app opens' };
const NAME: Record<string, string> = { splash: 'Opening screen', signin: 'Sign in', welcome1: 'Welcome 1', welcome2: 'Welcome 2', welcome3: 'Welcome 3', loading: 'Loading',
  empty: 'Empty pages', caughtup: 'All caught up', about: 'About', sharemark: 'Share and download mark', invite: 'Invite', website: 'Website', store: 'Store listing', notify: 'Notification sign-off' };
const nameOf = (k: string) => NAME[k] ?? (k.startsWith('m.') ? `Part: ${k.slice(2)}` : k);

export function Taglines() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Data | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const [lang, setLang] = useState('en'); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setD(await api<Data>('/admin/taglines')); } catch (e) { setMsg(loadError(e as Error)); } }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (x: Data) => { setBusy(true); setMsg(null);
    try { setD(await api<Data>('/admin/taglines', { method: 'PUT', body: { rotate: x.rotate, places: Object.fromEntries(Object.entries(x.places).map(([k, p]) => [k, { on: p.on, lines: Object.fromEntries(Object.entries(p.lines).map(([l, ls]) => [l, ls.filter(y => y.trim())])) }])) } })); setMsg('Taglines saved successfully.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const reset = async () => { if (!(await sure('Put back the old lines and turn every place on?'))) return; setBusy(true);
    try { setD(await api<Data>('/admin/taglines/reset', { method: 'POST' })); setMsg('The old lines are back.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const setPlace = (k: string, p: Place) => d && setD({ ...d, places: { ...d.places, [k]: p } });
  return <div className="grid">
    <Card title="Taglines"><p className="muted small">Short LoopVib lines on the opening, sign-in, welcome, loading, empty and About screens, on invites, and one line on each part's home. Turn on the switch "Taglines" to show them. People can hide them in Settings.</p>
      {d ? <div className="row mt" style={{ flexWrap: 'wrap' }}>
        <select aria-label="Rotate" value={d.rotate} onChange={e => setD({ ...d, rotate: e.target.value })}>{Object.entries(ROT).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        {Object.entries(LANG).map(([k, l]) => <button key={k} className={`btn sm ${lang === k ? '' : 'ghost'}`} onClick={() => setLang(k)}>{l}</button>)}
        <button className="btn sm" disabled={busy} onClick={() => save(d)}>Save</button>
        <button className="btn sm ghost" disabled={busy} onClick={reset}>Back to the old lines</button></div> : null}
      {msg ? <p className="small" role="status">{msg}</p> : null}</Card>
    {!d && !msg ? <p className="muted" role="status">Loading…</p> : null}
    {d ? Object.entries(d.places).map(([k, p]) => { const lines = p.lines[lang] ?? p.lines.en ?? [];
      return <Card key={k} title={nameOf(k)} extra={<div className="row"><Pill tone={p.on ? 'violet' : 'gray'}>{p.on ? 'On' : 'Off'}</Pill>
        <button className="btn sm ghost" onClick={() => setPlace(k, { ...p, on: !p.on })}>{p.on ? 'Turn off' : 'Turn on'}</button></div>}>
        {lang !== 'en' && !p.lines[lang] ? <p className="muted small">No {LANG[lang]} lines yet: people see the English ones.</p> : null}
        {lines.map((x, i) => <div key={i} className="row"><input className="grow" aria-label={`${nameOf(k)} line ${i + 1}`} maxLength={80} value={x}
          onChange={e => setPlace(k, { ...p, lines: { ...p.lines, [lang]: lines.map((y, j) => j === i ? e.target.value : y) } })} />
          <button className="btn sm ghost" disabled={lines.length <= 1} onClick={() => setPlace(k, { ...p, lines: { ...p.lines, [lang]: lines.filter((_, j) => j !== i) } })}>Remove</button></div>)}
        {lines.length < 5 ? <button className="btn sm ghost" onClick={() => setPlace(k, { ...p, lines: { ...p.lines, [lang]: [...lines, ''] } })}>Add a line</button> : null}
      </Card>; }) : null}
  </div>;
}
