/* Emoji people can send during a call, by how the call feels (backend call_extras.py). The switch is callEmoji, OFF. */
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { FEELS, emojiOf, type CallEmoji } from '../callSwitches';

export function CallEmojiCard() {
  const { Card } = KIT; const r = useApi<{ emoji: CallEmoji }>('/admin/calls/emoji'); const [t, setT] = useState<Partial<Record<keyof CallEmoji, string>>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const was = r.data?.emoji; if (!was) return r.error ? <Card title="Emoji in calls"><Off r={r} /></Card> : null;
  const now = Object.fromEntries(FEELS.map(([k]) => [k, t[k] === undefined ? was[k] : emojiOf(t[k]!)])) as CallEmoji; const same = JSON.stringify(now) === JSON.stringify(was);
  const save = async () => { const reason = await noted('Why change the emoji in calls? (5 letters or more)'); if (reason === null) return; setBusy(true); setMsg(null);
    try { await api('/admin/calls/emoji', { method: 'PUT', body: { emoji: now, was, reason } }); setT({}); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Emoji in calls"><p className="muted small">People choose how a call feels; in a group the host chooses. Up to 8 emoji each, with a space between them.</p>
    {FEELS.map(([k, l]) => <label key={k} className="small" style={{ display: 'block', marginBottom: 10 }}>{l}<input style={{ width: '100%', fontSize: 20 }} value={t[k] ?? was[k].join(' ')} onChange={e => setT({ ...t, [k]: e.target.value })} /></label>)}
    <button className="btn sm" disabled={busy || same || FEELS.some(([k]) => !now[k].length)} onClick={() => void save()}>Save</button>{msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
