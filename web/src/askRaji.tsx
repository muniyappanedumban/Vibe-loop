import { useEffect, useRef, useState } from 'react';
import { api, mediaSrc, uploadMedia } from './api';
import { FormError, useLoad } from './ui';
import { askRajiMay, askRajiVoice, clipName, fromLine, problem, recorderType, starters, type Answer } from './askRajiModel';
import { learnOn, type Home } from './learnModel';

/** May this person ask here? The two switches, then the server (the person's own RAJI switch, plan and pause count too). */
export function useAskRaji(f: Record<string, unknown> | null | undefined): boolean {
  const may = askRajiMay(f); return useLoad(() => (may ? api('/rji/support/capabilities').then(() => true).catch(() => false) : Promise.resolve(false)), [may]).data === true;
}
/** Help in the Ads Manager by text or voice: the same answers as RAJI's help in the app, from the help pages. It changes nothing and spends nothing. */
export function AskRajiPage({ f }: { f: Record<string, unknown> | null | undefined }) {
  const [q, setQ] = useState(''), [log, setLog] = useState<{ q: string; a: Answer }[]>([]), [busy, setBusy] = useState(false), [rec, setRec] = useState(false), [err, setErr] = useState<string | null>(null);
  const voice = useLoad(() => (askRajiVoice(f) ? api<{ listen: boolean; maxClipSec: number }>('/rji/voice/capabilities').catch(() => null) : Promise.resolve(null)), [askRajiVoice(f)]).data;
  const ideas = starters(useLoad(() => (learnOn(f) ? api<Home>('/support/help/home?module=glow&platform=web').catch(() => null) : Promise.resolve(null)), [learnOn(f)]).data);
  const R = (globalThis as { MediaRecorder?: typeof MediaRecorder }).MediaRecorder, type = recorderType(R), canSpeak = voice?.listen === true && type !== null && !!navigator.mediaDevices;
  const on = useRef<MediaRecorder | null>(null), gone = useRef(false), sound = useRef<HTMLAudioElement | null>(null);
  const quiet = () => { sound.current?.pause(); sound.current = null; globalThis.speechSynthesis?.cancel(); };
  useEffect(() => { gone.current = false; return () => { gone.current = true; if (on.current?.state === 'recording') on.current.stop(); quiet(); }; }, []);
  const add = (asked: string, a: Answer) => { if (gone.current) return; setLog(l => [{ q: asked, a }, ...l].slice(0, 20)); setQ('');
    const s = a.speak; quiet(); if (s?.engine === 'server' && s.url) { sound.current = new Audio(mediaSrc(s.url)); sound.current.play().catch(() => {}); } else if (s?.engine === 'device' && s.text && globalThis.speechSynthesis) { const u = new SpeechSynthesisUtterance(s.text); if (s.lang) u.lang = s.lang; u.rate = s.rate ?? 1; speechSynthesis.speak(u); } };
  const run = async (fn: () => Promise<void>) => { setBusy(true); setErr(null); try { await fn(); } catch (e) { if (!gone.current) setErr(e instanceof Error ? e.message : 'Not sent. Try again.'); } finally { if (!gone.current) setBusy(false); } };
  const send = (text: string) => { const p = problem(text); if (p) { setErr(p); return; } void run(async () => add(text.trim(), await api<Answer>('/rji/support/ask', { method: 'POST', body: { question: text.trim() } }))); };
  const listen = async () => {
    if (on.current?.state === 'recording') { on.current.stop(); return; }
    setErr(null); quiet(); let mic: MediaStream; try { mic = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { setErr('The microphone is off for this website. Allow it in your browser, or type.'); return; }
    if (gone.current) { mic.getTracks().forEach(t => t.stop()); return; }
    const r = new R!(mic, type ? { mimeType: type } : undefined), parts: Blob[] = []; on.current = r; const end = setTimeout(() => r.state === 'recording' && r.stop(), Math.max(5, voice?.maxClipSec ?? 60) * 1000 - 500);
    r.ondataavailable = e => { if (e.data.size) parts.push(e.data); };
    r.onstop = () => { clearTimeout(end); mic.getTracks().forEach(t => t.stop()); if (gone.current) return; setRec(false); const mime = (r.mimeType || 'audio/webm').split(';')[0];
      void run(async () => { const up = await uploadMedia(new File(parts, clipName(mime), { type: mime })); const a = await api<Answer>('/rji/support/voice', { method: 'POST', body: { url: up.url } }); add(a.heard || 'Your voice question', a); }); };
    r.start(); setRec(true);
  };
  return <section className="page narrow" data-mscreen="AskRajiPage" aria-labelledby="askraji-h">
    <h1 id="askraji-h">Ask RAJI</h1>
    <p className="muted">Help with the Ads Manager, in your language. RAJI answers from the help pages; it changes nothing and spends nothing.</p>
    <form className="card" onSubmit={e => { e.preventDefault(); send(q); }}>
      <div className="field"><label className="field__label" htmlFor="askraji-q">Your question</label><input id="askraji-q" value={q} maxLength={500} onChange={e => setQ(e.target.value)} /></div>
      <FormError err={err} />
      <div className="row"><button className="btn btn--primary" disabled={busy || rec}>{busy ? 'Asking…' : 'Ask'}</button>
        {canSpeak ? <button type="button" className="btn" aria-pressed={rec} disabled={busy} onClick={() => void listen()}>{rec ? 'Stop and ask' : 'Speak'}</button> : null}</div>
      {rec ? <p className="muted small" role="status">Listening. The recording is deleted once it is read.</p> : null}
      {!log.length && ideas.length ? <p className="row">{ideas.map(s => <button key={s} type="button" className="btn btn--link" disabled={busy || rec} onClick={() => send(s)}>{s}</button>)}</p> : null}
    </form>
    <div aria-live="polite">{log.map((x, i) => <article className="card" key={log.length - i}><b>{x.q}</b><p>{x.a.say ?? x.a.answer}</p>
      <p className="muted small">Automated answer{fromLine(x.a) ? `. ${fromLine(x.a)}` : ''}</p>
      {x.a.next || !x.a.answer ? <a className="btn" href="#/support">Write to our team</a> : null}</article>)}</div>
  </section>;
}
