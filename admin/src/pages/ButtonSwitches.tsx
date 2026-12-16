/* Every button of the app and the Ads Manager website, on or off (owner 16 Dec). Part of Screen switches, saved with the same bar.
   Must-have buttons (law, safety, sign-in, money, the way out of a page) have no switch; the server refuses them too. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { isOff, pick, plainPart, setButton, type Listed, type Saved } from '../buttonList';

export function ButtonSwitches({ e }: { e: any }) {
  const { ApiErr, Card, Pill, Search, Toggle } = KIT;
  const [list, setList] = useState<Listed[] | null>(null); const [err, setErr] = useState(''); const [q, setQ] = useState(''); const [onlyOff, setOnlyOff] = useState(false); const [page, setPage] = useState('');
  const load = () => { setErr(''); api<{ screens: Listed[] }>('/admin/buttons').then(r => setList(r.screens)).catch(x => setErr(x instanceof Error ? x.message : 'The buttons did not load.')); };
  useEffect(load, []);
  if (err) return <ApiErr msg={err} retry={load} />;
  if (!list) return <p className="loading">Loading the buttons…</p>;
    const mine: Saved | undefined = e.draft.buttons, above: Saved | undefined = e.inherited.buttons;
    const off = (s: string, w: string) => isOff(mine, above, s, w); const open = !!q.trim() || onlyOff || !!page;
    const shown = open ? pick(page ? list.filter(p => p.screen + p.part === page) : list, q, off, onlyOff) : [];
    const count = new Set(list.flatMap(p => p.buttons.filter(b => off(p.screen, b.words)).map(b => p.screen + '|' + b.words))).size;
    const flip = (s: string, w: string, on: boolean) => e.upd((d: any) => { const n = setButton(d.buttons, above, s, w, on); if (n) d.buttons = n; else delete d.buttons; });
    return <Card title="Buttons" extra={<div className="row"><Pill tone={count ? 'red' : 'gray'}>{count} off</Pill><Search v={q} set={setQ} ph="Find a button or page…" /></div>}>
      <p className="muted small">Every button is on until you turn it off here. “Always on” buttons are needed by law, for safety, sign-in and money, or to leave a page. To stop the whole feature, not only its button, use Features.</p>
      <div className="row"><select aria-label="Choose a page" value={page} onChange={ev => setPage(ev.target.value)}><option value="">Choose a page…</option>{[...list].sort((a, b) => plainPart(a.part).localeCompare(plainPart(b.part))).map(p => <option key={p.screen + p.part} value={p.screen + p.part}>{plainPart(p.part)} ({p.buttons.length})</option>)}</select>
      <label className="row small"><input type="checkbox" checked={onlyOff} onChange={ev => setOnlyOff(ev.target.checked)} /> Show only buttons that are off</label></div>
      {e.isLang && <p className="note">A language can’t switch buttons. Pick everyone, a zone or a creator tier above.</p>}
      {shown.length ? null : <p className="muted">{!open ? 'Find a button by its words, or choose a page.' : onlyOff ? 'No button is off.' : 'No button has these words.'}</p>}
      {shown.map(p => <details key={p.screen + p.part + String(open)} open={open && shown.length <= 30} className="mb"><summary><b>{plainPart(p.part)}</b> <span className="muted small">{p.buttons.length} {p.buttons.length === 1 ? 'button' : 'buttons'}{p.screen === '*' ? ' · off everywhere at once' : ''}</span></summary>
        {p.buttons.map(b => { const on = !off(p.screen, b.words); return <div key={b.words} className="frow"><div className="grow">{b.words}</div>
          {b.must ? <Pill tone="gray">always on</Pill> : <Toggle on={on} disabled={e.isLang} label={`${b.words}, ${plainPart(p.part)}`} onClick={() => flip(p.screen, b.words, !on)} />}</div>; })}
      </details>)}
    </Card>;
}
