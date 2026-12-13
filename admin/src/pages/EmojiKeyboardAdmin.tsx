/* Emoji keyboard (owner, 4 Dec; features.emojiKeyboard, OFF): our drawn emojis typed into chat, comments and posts.
   Staff turn it on or off and choose which packs it shows. Older apps always show the normal emoji in place of a drawn one. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Layer = Record<string, unknown> & { features?: Record<string, boolean>; emojiKeyboard?: { packs?: string[] } };
const PACKS: [string, string][] = [['vibe', 'VibeMoji (1000, Glow)'], ['bubble', 'BubbleMoji (1000, Hush)']];
/** Saved lists keep only known packs; none at all is refused (switch the keyboard off instead). */
export const cleanPacks = (l: unknown): string[] => PACKS.map(p => p[0]).filter(p => Array.isArray(l) && l.includes(p));

export function EmojiKeyboardAdmin() {
  const { Card, Toggle } = KIT;
  const [on, setOn] = useState<boolean | null>(null); const [packs, setPacks] = useState<string[]>([]);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const base = async () => ({ ...((await api<{ layers: Record<string, Layer> }>('/admin/config/layers')).layers.base ?? {}) }) as Layer;
  const load = useCallback(async () => {
    try { const b = await base(); setOn(b.features?.emojiKeyboard === true); const l = cleanPacks(b.emojiKeyboard?.packs); setPacks(l.length ? l : PACKS.map(p => p[0])); }
    catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (next: { on?: boolean; packs?: string[] }) => {
    if (next.packs && !next.packs.length) { setMsg('Keep at least one pack, or switch the keyboard off.'); return; }
    setBusy(true); setMsg(null);
    try { const b = await base();     // read again: only what changed here is replaced
      await api('/admin/config/base', { method: 'PUT', body: { ...b,
        ...(next.on !== undefined ? { features: { ...(b.features ?? {}), emojiKeyboard: next.on } } : {}),
        ...(next.packs ? { emojiKeyboard: { ...(b.emojiKeyboard ?? {}), packs: next.packs } } : {}) } });
      await load(); setMsg('Saved (versioned, kept in the history)'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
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
        <p className="muted small">Single emojis can still be taken out in VibeMoji Vault.</p>
      </>}
    </Card>
  </div>;
}
