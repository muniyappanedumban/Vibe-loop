/* Emoji keyboard (owner, 4 Dec; features.emojiKeyboard, OFF): our drawn emojis typed into chat, comments and posts.
   Staff turn it on or off and choose which packs it shows. Older apps always show the normal emoji in place of a drawn one. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { VIBEMOJI, vibemojiSvg } from '../vibemoji';

type Layer = Record<string, unknown> & { features?: Record<string, boolean>; emojiKeyboard?: { packs?: string[]; words?: Record<string, string[]> } };
const PACKS: [string, string][] = [['vibe', 'VibeMoji (1000, Glow)'], ['bubble', 'BubbleMoji (1000, Hush)'], ['icon', 'Icons (40)']];
/** The names of the app's icons, in the order of mobile/src/lib/mojiIcons.ts (mobile/test/mojiSuggest.test.ts keeps them the same). */
export const ICON_NAMES = ['Heart', 'Star', 'Fire', 'Gift', 'Music', 'Camera', 'Picture', 'Film', 'Calendar', 'Clock', 'Place', 'Trophy', 'Lightning', 'Bell', 'Book', 'Shop', 'Money', 'Wallet', 'Microphone', 'Chart', 'Idea', 'Flag', 'Lock', 'Done', 'Sparkle', 'Travel', 'World', 'Friends', 'Person', 'Chat', 'Home', 'Send', 'Saved', 'Look', 'Link', 'Search', 'Live', 'Art', 'Scissors', 'Smile'];
const nameOf = (k: string) => (k[0] === 'i' ? ICON_NAMES[Number(k.slice(1)) - 1] : k[0] === 'v' ? VIBEMOJI[Number(k.slice(1)) - 1]?.name : `BubbleMoji ${k.slice(1)}`) ?? k;
/** One word, small letters, at most 30. */
export const cleanWord = (w: string): string => w.normalize('NFC').toLowerCase().trim().split(/\s+/)[0].slice(0, 30);
/** Saved lists keep only known packs; none at all is refused (switch the keyboard off instead). */
export const cleanPacks = (l: unknown): string[] => PACKS.map(p => p[0]).filter(p => Array.isArray(l) && l.includes(p));

/** Sets, or with null removes, what one word suggests; the other words stay. */
export const withWord = (all: Record<string, string[]>, w: string, keys: string[] | null): Record<string, string[]> => { const { [w]: _, ...rest } = all; return keys?.length ? { ...rest, [w]: keys } : rest; };

export function EmojiKeyboardAdmin() {
  const { Card, Toggle } = KIT;
  const [on, setOn] = useState<boolean | null>(null); const [packs, setPacks] = useState<string[]>([]); const [tips, setTips] = useState(false); const [words, setWords] = useState<Record<string, string[]>>({});
  const [word, setWord] = useState(''); const [find, setFind] = useState(''); const [chosen, setChosen] = useState<string[]>([]);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const base = async () => ({ ...((await api<{ layers: Record<string, Layer> }>('/admin/config/layers')).layers.base ?? {}) }) as Layer;
  const load = useCallback(async () => {
    try { const b = await base(); setOn(b.features?.emojiKeyboard === true); setTips(b.features?.emojiSuggest !== false); setWords(b.emojiKeyboard?.words ?? {}); const l = cleanPacks(b.emojiKeyboard?.packs); setPacks(l.length ? l : PACKS.map(p => p[0])); }
    catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (next: { on?: boolean; tips?: boolean; packs?: string[]; word?: [string, string[] | null] }) => {
    if (next.packs && !next.packs.length) { setMsg('Keep at least one pack, or switch the keyboard off.'); return; }
    setBusy(true); setMsg(null);
    try { const b = await base();     // read again: only what changed here is replaced
      await api('/admin/config/base', { method: 'PUT', body: { ...b,
        ...(next.on !== undefined || next.tips !== undefined ? { features: { ...(b.features ?? {}), ...(next.on !== undefined ? { emojiKeyboard: next.on } : {}), ...(next.tips !== undefined ? { emojiSuggest: next.tips } : {}) } } : {}),
        ...(next.packs || next.word ? { emojiKeyboard: { ...(b.emojiKeyboard ?? {}), ...(next.packs ? { packs: next.packs } : {}), ...(next.word ? { words: withWord(b.emojiKeyboard?.words ?? {}, ...next.word) } : {}) } } : {}) } });
      await load(); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const q = find.trim().toLowerCase(); const hits = q ? [...ICON_NAMES.map((n, i) => [`i${i + 1}`, n, 'Icons'] as const), ...VIBEMOJI.map(m => [`v${m.id}`, m.name, m.category] as const)].filter(x => `${x[1]} ${x[2]}`.toLowerCase().includes(q)).slice(0, 32) : [];
  const addWord = async () => { const w = cleanWord(word); if (!w || !chosen.length) { setMsg('Type one word and choose at least one emoji or icon.'); return; } if (!(w in words) && Object.keys(words).length >= 300) { setMsg('Up to 300 words. Remove one first.'); return; } await save({ word: [w, chosen] }); setWord(''); setFind(''); setChosen([]); };
  const pic = (k: string) => (k[0] === 'v' ? <img aria-hidden alt="" width={28} height={28} src={`data:image/svg+xml,${encodeURIComponent(vibemojiSvg(Number(k.slice(1)), 'kw'))}`} /> : null);
  const flip = (p: string) => save({ packs: packs.includes(p) ? packs.filter(x => x !== p) : PACKS.map(q => q[0]).filter(q => q === p || packs.includes(q)) });
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Emoji keyboard">
      <p className="muted small">A smile button next to the text box in chat, comments and new posts opens our drawn emojis: recent, favourites, search in English and Hindi. Older apps, the website and other phones show the normal emoji in their place. Our emojis have no skin tones.</p>
      {on === null ? <p className="muted">Loading…</p> : <>
        <p><Toggle label="Emoji keyboard on" on={on} onClick={() => !busy && save({ on: !on })} /> {on ? 'On' : 'Off'}</p>
        <fieldset disabled={busy}><legend className="small">Packs shown</legend>
          {PACKS.map(([k, name]) => <label key={k} style={{ display: 'block' }}><input type="checkbox" checked={packs.includes(k)} onChange={() => flip(k)} /> {name}</label>)}
        </fieldset>
        <p><Toggle label="Suggest while typing" on={tips} onClick={() => !busy && save({ tips: !tips })} /> {tips ? 'Suggestions on' : 'Suggestions off'}</p>
        <p className="muted small">Our emojis and icons for the words being typed, in English and Hindi. It is worked out on the phone; what people type isn't sent to us.</p>
        <p className="muted small">Single emojis can still be taken out in VibeMoji Vault.</p>
        <p className="small">LoopVib's mood emoji, send effects and chat moods: <a href="#/chatmoods">Chat moods and effects</a></p>
      </>}
    </Card>
    <Card title="Your own suggestions">
      <p className="muted small">Choose what one word suggests, in any language. Yours come first, before the built-in ones.</p>
      <fieldset disabled={busy}>
        <p><label>Word <input value={word} maxLength={30} onChange={e => setWord(e.target.value)} /></label> <label>Find an emoji or icon <input value={find} onChange={e => setFind(e.target.value)} placeholder="Love, Party, Gift…" /></label></p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>{[...chosen.filter(k => !hits.some(h => h[0] === k)).map(k => [k, nameOf(k)] as const), ...hits].map(([k, n]) => <button key={k} type="button" aria-pressed={chosen.includes(k)} className={chosen.includes(k) ? 'btn' : 'btn ghost'} onClick={() => setChosen(c => (c.includes(k) ? c.filter(x => x !== k) : [...c, k].slice(0, 8)))}>{pic(k)} {n}</button>)}</div>
        <p><button type="button" className="btn" onClick={() => void addWord()}>Save word</button></p>
        {Object.entries(words).sort(([a], [b]) => a.localeCompare(b)).map(([w, ks]) => <p key={w}><strong>{w}</strong>: {ks.map(nameOf).join(', ')} <button type="button" className="btn ghost" onClick={() => { setWord(w); setChosen(ks); }}>Change</button> <button type="button" className="btn ghost" onClick={() => void save({ word: [w, null] })}>Remove</button></p>)}
      </fieldset>
    </Card>
  </div>;
}
