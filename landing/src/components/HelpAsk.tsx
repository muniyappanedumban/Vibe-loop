// Owner, 4 Dec: a help box on the website (features.landingHelpAsk, OFF). It answers only from our published help articles
// (backend public_help_ask.py, our own model, no paid service) and says so; nothing found = the contact page.
// Shown only when the server says it is on, so an OFF switch or an older server shows nothing at all.
import { useEffect, useId, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { config } from '../config';

type Answer = { answer: string | null; source?: { slug: string; title: string }; more?: { slug: string; title: string }[]; contact?: boolean };
const get = async <T,>(path: string): Promise<T | null> => {
  if (!config.apiBaseUrl) return null;
  const ctrl = new AbortController(); const t = setTimeout(() => ctrl.abort(), 15000);
  try { const r = await fetch(config.apiBaseUrl + path, { credentials: 'omit', signal: ctrl.signal, headers: { Accept: 'application/json' } }); return r.ok ? await r.json() as T : null; }
  catch { return null; } finally { clearTimeout(t); }
};

// Ask VibeLoop (owner decision 9, 13 Dec): language chips, suggested questions, the never-share-codes line, a person one tap away.
const LANGS: [string, string][] = [['en', 'English'], ['hi', 'हिंदी'], ['ta', 'தமிழ்'], ['hinglish', 'Hinglish']];
const SUGG = ['Delete my account', 'Forgot password', 'What is Hush?', 'Advertise on VibeLoop'];

export function HelpAsk() {
  const [lang, setLang] = useState('en'); const [shown, setShown] = useState<string[]>(LANGS.map(l => l[0])); const [voted, setVoted] = useState(false);
  const [on, setOn] = useState(false); const [open, setOpen] = useState(false);
  const [q, setQ] = useState(''); const [busy, setBusy] = useState(false); const [res, setRes] = useState<Answer | 'error' | null>(null);
  const id = useId(); const input = useRef<HTMLInputElement>(null);
  useEffect(() => { let live = true; get<{ on: boolean; langs?: string[] }>('/public/help/ask/status').then(s => { if (!live) return; setOn(s?.on === true); if (s?.langs?.length) { setShown(s.langs); if (!s.langs.includes('en')) setLang(s.langs[0]); } }); return () => { live = false; }; }, []);
  useEffect(() => { if (open) input.current?.focus(); }, [open]);
  if (!on) return null;
  const run = async (text: string) => {
    const t = text.trim(); if (t.length < 2 || busy) return;
    setBusy(true); setRes(null); setVoted(false);
    const r = await get<Answer>(`/public/help/ask?q=${encodeURIComponent(t.slice(0, 200))}&lang=${lang}`); setRes(r ?? 'error'); setBusy(false);
  };
  const ask = (e: React.FormEvent) => { e.preventDefault(); void run(q); };
  const pick = (t: string) => { setQ(t); void run(t); };
  const vote = async (slug: string, helpful: boolean) => {
    setVoted(true);
    if (!config.apiBaseUrl) return;
    try { await fetch(config.apiBaseUrl + '/public/help/ask/vote', { method: 'POST', credentials: 'omit', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ slug, helpful }) }); } catch { /* a lost vote is fine */ }
  };
  return <div className="help-ask">
    {open ? <section className="help-ask-panel" role="dialog" aria-labelledby={`${id}-t`} onKeyDown={e => { if (e.key === 'Escape') setOpen(false); }}>
      <header><h2 id={`${id}-t`}>Ask VibeLoop</h2><button type="button" className="help-ask-x" onClick={() => setOpen(false)} aria-label="Close help">×</button></header>
      <p className="help-ask-note">Answers come from our help articles, picked automatically. For anything else, contact us.</p>
      <div className="help-ask-chips" role="group" aria-label="Language">
        {LANGS.filter(([k]) => shown.includes(k)).map(([k, label]) => <button key={k} type="button" className={'help-ask-chip' + (lang === k ? ' on' : '')} aria-pressed={lang === k} onClick={() => setLang(k)}>{label}</button>)}
      </div>
      <form onSubmit={ask}>
        <label htmlFor={`${id}-q`} className="visually-hidden">Your question</label>
        <input ref={input} id={`${id}-q`} value={q} onChange={e => setQ(e.target.value)} maxLength={200} placeholder="For example: I forgot my password" autoComplete="off" />
        <button type="submit" className="btn btn--primary" disabled={busy || q.trim().length < 2}>{busy ? 'Looking…' : 'Ask'}</button>
      </form>
      <div className="help-ask-chips">{SUGG.map(t => <button key={t} type="button" className="help-ask-chip" onClick={() => pick(t)}>{t}</button>)}</div>
      <div aria-live="polite">
        {res === 'error' ? <p>That didn't work. Check your connection and try again, or <Link to="/contact">contact us</Link>.</p>
          : res && res.answer ? <div className="help-ask-answer">
              <p>{res.answer}</p>
              {res.source ? <p className="help-ask-src">From the help article: {res.source.title}. More on our <Link to="/help">help page</Link>.</p> : null}
              {res.source ? <p className="help-ask-src">{voted ? 'Thanks for telling us.' : <>Was this helpful? <button type="button" className="help-ask-chip" onClick={() => vote(res.source!.slug, true)}>Yes</button> <button type="button" className="help-ask-chip" onClick={() => vote(res.source!.slug, false)}>No</button></>}</p> : null}
              {res.more?.length ? <><p className="help-ask-src">Related articles:</p><ul>{res.more.map(m => <li key={m.slug}>{m.title}</li>)}</ul></> : null}
            </div>
          : res ? <p>We couldn't find this in our help articles. Please <Link to="/contact">contact us</Link> and a person will answer.</p> : null}
        {res && res !== 'error' ? <>
          <p className="help-ask-safe">VibeLoop will never ask for your password or the code we send you.</p>
          <p className="help-ask-src">Not what you needed? <Link to="/contact">Talk to a person</Link></p>
        </> : null}
      </div>
    </section> : null}
    <button type="button" className="help-ask-open btn btn--prism" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close help' : 'Ask for help'}</button>
  </div>;
}
