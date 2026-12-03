/* R127: the word lists that send public text to staff (safety_words.py, features.safetyWords OFF). A match is only an alert: nothing is blocked. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { TYPE_TEXT } from '../safetyDesk';
import { ALLOW, changes, type Words } from '../safetyWords';

export function SafetyWords() {
  const { Card, Pill } = KIT;
  const [w, setW] = useState<Words | null>(null); const [draft, setDraft] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [text, setText] = useState(''); const [found, setFound] = useState<string | null>(null);
  const load = useCallback(() => { api<Words>('/admin/safety/words').then(setW).catch(e => setMsg((e as Error).message)); }, []);
  useEffect(() => { load(); }, [load]);
  if (!w) return <Card title="Word lists"><p className="small">{msg ?? 'Loading…'}</p></Card>;
  const body = changes(w, draft);
  const save = async () => { if (!body) return; setBusy(true); setMsg(null); try { setW(await api<Words>('/admin/safety/words', { method: 'PUT', body })); setDraft({}); setMsg('Saved. It can take 30 seconds to apply.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const check = async () => { setBusy(true); setFound(null); try { const r = await api<{ category: string | null; match: string | null }>('/admin/safety/words/test', { method: 'POST', body: { text } });
    setFound(r.category ? `Staff would be told: ${TYPE_TEXT[r.category] ?? r.category} (${r.match})` : 'No match'); } catch (e) { setFound((e as Error).message); } finally { setBusy(false); } };
  const box = (k: string, name: string, now: string[]) => <label key={k} className="small">{name}<textarea rows={6} value={draft[k] ?? now.join('\n')} onChange={e => setDraft({ ...draft, [k]: e.target.value })} /></label>;
  return <Card title="Word lists for public text" extra={<Pill tone={w.on ? 'mint' : 'amber'}>{w.on ? 'On' : 'Off'}</Pill>}>
    <p className="muted small">A match adds an alert above for staff to decide. Nothing is blocked or deleted, and private chats are never read. Write one phrase per line. "ganja + sale" means both words, close together.</p>
    <div className="grid">{w.categories.map(c => box(c, TYPE_TEXT[c] ?? c, w.lists[c] ?? []))}{box(ALLOW, 'Harmless phrases, never matched', w.allow)}</div>
    <div className="row mt"><button className="btn sm" disabled={busy || !body} onClick={save}>Save word lists</button>{msg ? <span className="small" role="status">{msg}</span> : null}</div>
    <div className="row mt"><input aria-label="Try a sentence" placeholder="Try a sentence against the saved lists" maxLength={2000} value={text} onChange={e => setText(e.target.value)} />
      <button className="btn sm ghost" disabled={busy || !text.trim()} onClick={check}>Try it</button>{found ? <span className="small" role="status">{found}</span> : null}</div>
  </Card>;
}
