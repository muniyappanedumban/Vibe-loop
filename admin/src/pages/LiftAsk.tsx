// Ask RAJI about Lift, by voice or text (server lift_raji.py; rji and liftRaji, OFF). Counts only: no person, no place. It changes nothing.
import { useEffect, useRef, useState } from 'react';
import { KIT } from '../App';
import { api, uploadFile } from '../api';

type Said = { say: string; heard?: string | null; facts: Record<string, number> };
const WORDS: [string, string][] = [['running', 'Running'], ['asking', 'Looking for a driver'], ['late', 'Late'], ['done', 'Finished today'], ['missed', 'Did not come'], ['cancelled', 'Cancelled today'], ['ended', 'Nobody took it'], ['vehicles', 'Vehicles to check']];
export default function LiftAsk() {
  const { Card } = KIT; const [q, setQ] = useState(''), [r, setR] = useState<Said | null>(null), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false), [on, setOn] = useState(false); const [open, setOpen] = useState(false); const rec = useRef<MediaRecorder | null>(null);
  useEffect(() => { api<{ on: boolean }>('/admin/lift/raji').then(x => setOpen(x.on)).catch(() => {}); return () => rec.current?.stop(); }, []);
  const ask = async (b: { text?: string; url?: string }) => { setBusy(true); setMsg(''); try { const x = await api<Said>('/admin/lift/raji', { method: 'POST', body: b }); setR(x); if (b.url && 'speechSynthesis' in window) window.speechSynthesis.speak(new SpeechSynthesisUtterance(x.say)); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const talk = async () => {
    if (rec.current) { rec.current.stop(); return; }
    try { const s = await navigator.mediaDevices.getUserMedia({ audio: true }); const m = new MediaRecorder(s), parts: Blob[] = []; rec.current = m; setOn(true); const end = setTimeout(() => m.state === 'recording' && m.stop(), 20_000);
      m.ondataavailable = e => { parts.push(e.data); };
      m.onstop = async () => { clearTimeout(end); s.getTracks().forEach(t => t.stop()); rec.current = null; setOn(false); const type = (m.mimeType || 'audio/webm').split(';')[0]; try { const up = await uploadFile(new File(parts, type === 'audio/mp4' ? 'ask.m4a' : 'ask.webm', { type })); await ask({ url: up.url }); } catch (e) { setMsg((e as Error).message); } };
      m.start();
    } catch { setMsg('The microphone is not allowed in this browser.'); }
  };
  if (!open) return null;
  return <Card title="Ask about Lift"><div className="frow"><input aria-label="Ask RAJI about Lift" value={q} maxLength={300} placeholder="What is late?" onChange={e => setQ(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && q.trim().length > 1) ask({ text: q }); }} />
      <button className="btn" disabled={busy || q.trim().length < 2} onClick={() => ask({ text: q })}>Ask</button><button className="btn ghost" disabled={busy} onClick={talk}>{on ? 'Stop' : 'Speak'}</button></div>
    {msg ? <p role="alert">{msg}</p> : null}{r ? <><p aria-live="polite">{r.heard ? <span className="muted">You said: {r.heard}. </span> : null}{r.say}</p><table><tbody>{WORDS.map(([k, l]) => <tr key={k}><td>{l}</td><td>{r.facts[k] ?? 0}</td></tr>)}</tbody></table></> : null}</Card>;
}
