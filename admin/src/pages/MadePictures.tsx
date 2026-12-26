/* Study cards, turning photos, notes about edited pictures and words for pictures (new engines, owner's yes, 26 Dec 2026). Shown on the page "What people make".
   Server: deck_share.py, spin_view.py, edited_signs.py, picture_words.py. Every part starts OFF; who gets it is on the Switch desk, its numbers and choices on App settings. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Calm } from '../calmView';
import { Off, SwitchHere } from '../TurnOn';
import { useSave } from './OtherApps';
import { byLine, note, Pick, src, Wait, when, type By } from './MadeByPeople';

const Photo = ({ url, alt, size = 160 }: { url: string | null; alt: string; size?: number }) => url ? <Calm label="picture"><img src={src(url)} alt={alt} style={{ maxWidth: size, maxHeight: size }} /></Calm> : <span className="muted small">The picture is gone</span>;
const More = ({ q }: { q: string }) => <a className="btn ghost sm" href={`#/userapp?q=${encodeURIComponent(q)}`}>Numbers and choices</a>;

type Deck = { id: string; by: By; title: string; subject: string; n: number; got: number; at: number; state: string; public: boolean; note: string | null; cards: { f: string; b: string }[] };
const DECK = [['wait', 'Waiting for you'], ['open', 'For everybody'], ['off', 'Not allowed']] as const;
export function Decks() {
  const { Card } = KIT; const [s, setS] = useState<typeof DECK[number][0]>('wait'), [open, setOpen] = useState(''); const q = useApi<{ items: Deck[] }>(`/admin/decks?state=${s}`), c = useApi<{ review: boolean; teachersOnly: boolean }>('/admin/decks/settings'); const { busy, save, say } = useSave(() => { q.reload(); c.reload(); });
  const rule = (body: { review: boolean; teachersOnly: boolean }) => void save('Change the rules for shared study cards.', reason => api('/admin/decks/settings', { method: 'PUT', body: { ...body, reason } }));
  const decide = async (x: Deck, ok: boolean) => { const n = await note(`${ok ? 'Allow for everybody' : 'Do not allow'}: ${x.title}.`, ok ? 'Your cards are open for everybody. Thank you.' : ''); if (n) void save(x.title, () => api(`/admin/decks/${x.id}`, { method: 'POST', body: { ok, note: n } })); };
  return <Card title="Shared study cards"><p className="muted">People give a set of their study cards to a friend, or to everybody. A set from friend to friend is private: you see one of those only when somebody reports it.</p><SwitchHere k="deckShare" />
    {c.error ? <Off r={c} /> : !c.data ? <Wait /> : <div className="mt"><label><input type="checkbox" checked={c.data.review} disabled={busy} onChange={e => rule({ ...c.data!, review: e.target.checked })} /> Staff look at each set before everybody can take it</label><br />
      <label><input type="checkbox" checked={c.data.teachersOnly} disabled={busy} onChange={e => rule({ ...c.data!, teachersOnly: e.target.checked })} /> Only checked teachers may share with everybody</label></div>}
    <div className="mt row wrap"><Pick v={s} set={setS} all={DECK} label="Which sets" /><More q="study cards" /></div>{say}
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : q.data.items.length ? <table className="tbl mt"><tbody>{q.data.items.map(x => <tr key={x.id}><td><b>{x.title}</b>, {x.subject}<div className="small muted">{byLine(x.by)}, {when(x.at)}. {x.n} cards. Taken {x.got} times.</div>{x.note ? <div className="small">Your note: {x.note}</div> : null}
      {open === x.id ? <ol className="small mt">{x.cards.map((k, i) => <li key={i}><b>{k.f}</b>: {k.b}</li>)}</ol> : null}</td>
      <td className="r"><button className="btn sm ghost" aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? '' : x.id)}>{open === x.id ? 'Close' : 'Read the cards'}</button> {s === 'open' ? null : <button className="btn sm" disabled={busy} onClick={() => void decide(x, true)}>Allow for everybody</button>} {s === 'off' ? null : <button className="btn sm ghost" disabled={busy} onClick={() => void decide(x, false)}>Do not allow</button>}</td></tr>)}</tbody></table> : <p className="muted mt">Nothing here.</p>}</Card>;
}

type Spin = { id: string; product: string | null; store: string | null; pictures: string[]; n: number; bytes: number; note: string | null; at: number };
const SPIN = [['wait', 'Waiting for you'], ['open', 'Shown'], ['off', 'Not shown']] as const;
/** The product turned with a slider, as a buyer would turn it. */
function Turn({ x }: { x: Spin }) { const [i, setI] = useState(0); return x.pictures.length ? <div><Photo url={x.pictures[Math.min(i, x.pictures.length - 1)]} alt={`${x.product ?? 'The product'}, photo ${i + 1} of ${x.pictures.length}`} size={220} /><input type="range" min={0} max={x.pictures.length - 1} value={i} onChange={e => setI(Number(e.target.value))} aria-label={`Turn ${x.product ?? 'the product'}`} style={{ width: 220, display: 'block' }} /></div> : <span className="muted small">The photos are gone</span>; }
export function Spins() {
  const { Card } = KIT; const [s, setS] = useState<typeof SPIN[number][0]>('wait'), [find, setFind] = useState(''); const q = useApi<{ items: Spin[] }>(`/admin/spins?state=${s}&q=${encodeURIComponent(find.trim())}`); const { busy, save, say } = useSave(q.reload);
  const no = async (x: Spin) => { const n = await note(`Do not show the turning photos of ${x.product ?? 'this product'}.`); if (n) void save(x.product ?? 'Turning photos', () => api(`/admin/spins/${x.id}`, { method: 'POST', body: { ok: false, note: n } })); };
  return <Card title="Products that turn"><p className="muted">A store takes photos all around a product, and the buyer turns it. Move the slider to look at all sides. Say no to photos of another product, of people, or with a phone number on them.</p><SwitchHere k="spinView" />
    <div className="mt row wrap"><Pick v={s} set={setS} all={SPIN} label="Which photos" /><input value={find} maxLength={40} placeholder="Product or store" aria-label="Find a product or a store" onChange={e => setFind(e.target.value)} /><More q="turn it round" /></div>{say}
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : q.data.items.length ? <table className="tbl mt"><tbody>{q.data.items.map(x => <tr key={x.id}><td><Turn x={x} /></td><td><b>{x.product ?? 'The product is gone'}</b><div className="small muted">{x.store ?? 'The store is gone'}, {when(x.at)}. {x.n} photos, {(x.bytes / 1e6).toFixed(1)} MB.</div>{x.note ? <div className="small">Your note: {x.note}</div> : null}</td>
      <td className="r">{s === 'open' ? null : <button className="btn sm" disabled={busy} onClick={() => void save(x.product ?? 'Turning photos', () => api(`/admin/spins/${x.id}`, { method: 'POST', body: { ok: true, note: '' } }))}>Show it</button>} {s === 'off' ? null : <button className="btn sm ghost" disabled={busy} onClick={() => void no(x)}>Do not show</button>}</td></tr>)}</tbody></table> : <p className="muted mt">Nothing here.</p>}</Card>;
}

type Sign = { id: string; url: string | null; signs: string[]; by: By; of: By; why: string | null; note: string | null; at: number; used: string[] };
const SIGN = [['ask', 'Asked to look'], ['on', 'With the note'], ['off', 'Note taken away']] as const; const SAYS: Record<string, string> = { tool: 'an editing tool wrote its name in it', made: 'a picture-making tool wrote its name in it', mark: 'it carries the hidden mark of another picture' };
export function Edited() {
  const { Card } = KIT; const [s, setS] = useState<typeof SIGN[number][0]>('ask'); const q = useApi<{ items: Sign[] }>(`/admin/edited-signs?state=${s}`); const { busy, save, say } = useSave(q.reload);
  const decide = async (x: Sign, show: boolean) => { const n = await note(show ? 'The note “May be edited” stays under this picture.' : 'Take the note “May be edited” away from this picture.', show ? '' : 'We looked at it. The note is gone.'); if (n) void save('May be edited', () => api(`/admin/edited-signs/${x.id}`, { method: 'POST', body: { show, note: n } })); };
  return <Card title="May be edited"><p className="muted">A picture with signs of a tool gets a quiet note under the post. It is a hint and never a proof, so nothing else happens to the post. The person who posted it can ask you to look.</p><SwitchHere k="editedSigns" />
    <div className="mt row wrap"><Pick v={s} set={setS} all={SIGN} label="Which pictures" /><More q="may be edited" /></div>{say}
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : q.data.items.length ? <table className="tbl mt"><tbody>{q.data.items.map(x => <tr key={x.id}><td><Photo url={x.url} alt="The picture" /></td><td><div>Why: {x.signs.map(k => SAYS[k] ?? k).join('; ')}.</div>{x.of ? <div className="small">First posted by {byLine(x.of)}.</div> : null}{x.why ? <div>They say: {x.why}</div> : null}<div className="small muted">{byLine(x.by)}, {when(x.at)}.</div>{x.note ? <div className="small">Your note: {x.note}</div> : null}</td>
      <td className="r">{s === 'on' ? null : <button className="btn sm ghost" disabled={busy} onClick={() => void decide(x, true)}>{s === 'ask' ? 'The note stays' : 'Show the note again'}</button>} {s === 'off' ? null : <button className="btn sm" disabled={busy} onClick={() => void decide(x, false)}>Take the note away</button>}</td></tr>)}</tbody></table> : <p className="muted mt">Nothing here.</p>}</Card>;
}

type Seen = { id: string; post: string; url: string | null; seen: { text?: string } | null; wrong: number; by: By; note: string | null; at: number };
const SEEN = [['flag', 'People say it is wrong'], ['ok', 'Shown'], ['off', 'Not shown']] as const;
export function Words() {
  const { Card } = KIT; const [s, setS] = useState<typeof SEEN[number][0]>('flag'); const q = useApi<{ items: Seen[] }>(`/admin/picture-words?state=${s}`); const { busy, save, say } = useSave(q.reload);
  const decide = async (x: Seen, show: boolean) => { const n = await note(show ? 'Show these words again.' : 'Do not show the words of this picture.', show ? 'The words are right.' : ''); if (n) void save('Pictures in words', () => api(`/admin/picture-words/${x.id}`, { method: 'POST', body: { show, note: n } })); };
  return <Card title="Pictures in words"><p className="muted">For people who use a screen reader: a picture without a description says what is on it. It names colours, light and the words in the picture, never who a person is. The author can write their own or turn it off.</p><SwitchHere k="pictureWords" />
    <div className="mt row wrap"><Pick v={s} set={setS} all={SEEN} label="Which pictures" /><More q="pictures in words" /></div>{say}
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : q.data.items.length ? <table className="tbl mt"><tbody>{q.data.items.map(x => <tr key={x.id}><td><Photo url={x.url} alt="The picture" /></td><td><div>{x.seen?.text ? <>Words read in it: “{x.seen.text}”</> : 'No words were read in it.'}</div><div className="small muted">{byLine(x.by)}, {when(x.at)}. {x.wrong} say it is wrong.</div>{x.note ? <div className="small">Your note: {x.note}</div> : null}</td>
      <td className="r">{s === 'ok' || !x.seen ? null : <button className="btn sm" disabled={busy} onClick={() => void decide(x, true)}>Show it</button>} {s === 'off' ? null : <button className="btn sm ghost" disabled={busy} onClick={() => void decide(x, false)}>Do not show it</button>}</td></tr>)}</tbody></table> : <p className="muted mt">Nothing here.</p>}</Card>;
}
