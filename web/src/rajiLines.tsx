// Ideas by RAJI beside a field of an ad (features.adsTaglineIdeas and rjiAds, both OFF). One sentence, a few lines, and a click puts one into the field, where every word can be changed.
// Nothing is saved or sent, and our team still checks the ad.
import { useState } from 'react';
import { api } from './api';
import { fits, footer, ideasOn, problem, said, switchedOff, type Ideas } from './rajiLinesModel';
import { Field, FormError, useAction, useLoad } from './ui';

export function RajiLines({ about, kind, max = 80, pick }: { about: string; kind: 'headline' | 'tagline'; max?: number; pick: (line: string) => void }) {
  const on = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => ideasOn(c.features)).catch(() => false), []).data === true;
  const [open, setOpen] = useState(false); const [own, setOwn] = useState<string | null>(null); const [got, setGot] = useState<Ideas | null>(null); const a = useAction();
  if (!on) return null;
  if (!open) return <button type="button" className="btn btn--link" onClick={() => setOpen(true)}>Ideas by RAJI</button>;
  const text = said(own, about), lines = got ? fits(got, max) : [];
  const write = () => a.run(async () => { const p = problem(text); if (p) throw new Error(p); setGot(null); setGot(await api<Ideas>('/ads/taglines/ideas', { method: 'POST', body: { about: text, kind } })); });
  const turnOn = async () => { if (await a.run(() => api('/rji/settings', { method: 'PUT', body: { switches: { ads: true } } }))) await write(); };      // their own RAJI switch for ads starts off: one press here instead of a trip to the app
  return <div className="notice" data-raji-lines>
    <Field label="What is the ad about?" hint="One sentence is enough."><textarea rows={2} maxLength={400} value={own ?? about} onChange={e => setOwn(e.target.value)} /></Field>
    <div className="row"><button type="button" className="btn" disabled={a.busy} onClick={() => void write()}>{a.busy ? 'Writing…' : got ? 'Try again' : 'Write ideas'}</button>
      <button type="button" className="btn btn--link" onClick={() => setOpen(false)}>Close</button></div>
    <FormError err={a.err} />{switchedOff(a.err) ? <button type="button" className="btn" disabled={a.busy} onClick={() => void turnOn()}>Turn on and write ideas</button> : null}
    <div role="status">{lines.length ? <ul className="ideas">{lines.map(l => <li key={l}><button type="button" className="btn btn--link" onClick={() => { pick(l); setOpen(false); }}>{l}</button></li>)}</ul> : null}
      {got ? <p className="muted small">{footer(got, lines.length)}</p> : null}</div>
  </div>;
}
