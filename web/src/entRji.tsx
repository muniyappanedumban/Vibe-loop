import { useState } from 'react';
import { api } from './api';
import { FormError, useLoad } from './ui';
import { questionProblem, shownAnswer, sourceLine, starters, type EntRjiAnswer, type EntRjiInfo } from './entRjiRules';

/** The company panel's "rji" section (LoopVib for Enterprise). Mount it only when rjiShown(me.sections) is true; the server answers 404
 *  while rji, enterprise, entRji or the company's own rji switch is off, and then this shows nothing. */
export function EntRji() {
  const info = useLoad(() => api<EntRjiInfo>('/ent/rji'), []);
  const [q, setQ] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const [log, setLog] = useState<{ q: string; a: EntRjiAnswer }[]>([]);
  if (info.loading) return <p className="muted">Loading…</p>;
  if (!info.data?.on) return null;
  const send = async (text: string) => {
    const p = questionProblem(text); if (p) { setErr(p); return; }
    setBusy(true); setErr(null);
    try { const a = await api<EntRjiAnswer>('/ent/rji/ask', { method: 'POST', body: { question: text.trim() } }); setLog(l => [{ q: text.trim(), a }, ...l].slice(0, 20)); setQ(''); }
    catch (e) { setErr(e instanceof Error ? e.message : 'The question was not sent. Try again.'); } finally { setBusy(false); }
  };
  return (
    <section data-mscreen="EntRji" aria-labelledby="entrji-h">
      <h1 id="entrji-h">Ask about your company</h1>
      <p className="muted">{sourceLine(info.data)}</p>
      <form className="card" onSubmit={e => { e.preventDefault(); void send(q); }}>
        <label htmlFor="entrji-q">Your question</label>
        <input id="entrji-q" value={q} maxLength={500} onChange={e => setQ(e.target.value)} placeholder="How many branches do we have?" />
        <FormError err={err} />
        <button className="btn btn--primary" disabled={busy}>{busy ? 'Asking…' : 'Ask'}</button>
        {starters(info.data.topics).length ? <p className="muted small">Try: {starters(info.data.topics).map(s => <button key={s} type="button" className="btn btn--ghost" disabled={busy} onClick={() => void send(s)}>{s}</button>)}</p> : null}
      </form>
      <ol className="list" aria-live="polite">
        {log.map((x, i) => { const s = shownAnswer(x.a); return (
          <li key={log.length - i}><b>{x.q}</b><br />{s.text}
            <br /><span className="muted small">Automated answer · {s.from}{s.sources.length ? `: ${s.sources.map(p => p.title).join(', ')}` : ''}</span></li>); })}
      </ol>
    </section>
  );
}
