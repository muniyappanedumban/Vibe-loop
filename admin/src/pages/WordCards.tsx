/* Word cards (R72, features.wordCards OFF): words in one Indian language with the same word in another, shown on Tongue Swap.
   Written by the team, never machine-made, and each card names who checked it (owner's decision 6: a native speaker checks).
   GET/PUT /admin/word-cards. Needs content.read (view) / content.write (change). */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';

type WCard = { word: string; lang: string; other: string; otherLang: string; note: string; checkedBy: string };
const EMPTY: WCard = { word: '', lang: 'hi', other: '', otherLang: 'en', note: '', checkedBy: '' };

export function WordCardsPage() {
  const { Gate, Card } = KIT;
  const r = useApi<{ items: WCard[] }>('/admin/word-cards');
  const [items, setItems] = useState<WCard[]>([]); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (r.data) setItems(r.data.items); }, [r.data]);
  const set = (i: number, k: keyof WCard, v: string) => setItems(x => x.map((c, j) => (j === i ? { ...c, [k]: v } : c)));
  const save = async () => {
    if (items.some(c => !c.word.trim() || !c.other.trim() || c.checkedBy.trim().length < 2)) return setMsg('Each card needs both words and the name of who checked it');
    setBusy(true); setMsg(null);
    try { await api('/admin/word-cards', { method: 'PUT', body: { items } }); setMsg('Saved successfully.'); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Not saved'); } finally { setBusy(false); }
  };
  return <Card title="Word cards"><p className="muted small">People see these cards on Tongue Swap.</p> <SwitchHere k={'wordCards'} />
    <Gate rs={[r]}>{() => <>
      <table><thead><tr><th>Word</th><th>Language</th><th>Other word</th><th>Language</th><th>Note</th><th>Checked by</th><th /></tr></thead><tbody>
        {items.map((c, i) => <tr key={i}>
          <td><input aria-label="Word" value={c.word} maxLength={40} onChange={e => set(i, 'word', e.target.value)} /></td>
          <td><input aria-label="Language code" value={c.lang} maxLength={3} size={3} onChange={e => set(i, 'lang', e.target.value.toLowerCase())} /></td>
          <td><input aria-label="Other word" value={c.other} maxLength={40} onChange={e => set(i, 'other', e.target.value)} /></td>
          <td><input aria-label="Other language code" value={c.otherLang} maxLength={3} size={3} onChange={e => set(i, 'otherLang', e.target.value.toLowerCase())} /></td>
          <td><input aria-label="Note" value={c.note} maxLength={120} onChange={e => set(i, 'note', e.target.value)} /></td>
          <td><input aria-label="Checked by" value={c.checkedBy} maxLength={60} onChange={e => set(i, 'checkedBy', e.target.value)} /></td>
          <td><button className="btn sm ghost" onClick={() => setItems(x => x.filter((_, j) => j !== i))}>Remove</button></td>
        </tr>)}
      </tbody></table>
      <div className="row" style={{ gap: 8, marginTop: 8 }}>
        <button className="btn sm ghost" disabled={items.length >= 500} onClick={() => setItems(x => [...x, { ...EMPTY }])}>Add a card</button>
        <button className="btn ink" disabled={busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
      </div>
      {msg && <p className="note">{msg}</p>}
    </>}</Gate>
  </Card>;
}
