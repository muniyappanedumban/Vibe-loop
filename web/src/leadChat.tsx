import { AlertLogo } from './ui';
import { useState } from 'react';
import { api, ApiError } from './api';

// vl5 audit #7: the web twin of mobile LeadChatBtn. Same server rule: POST /business/leads/{id}/chat only works when features.leadChat is on
// (404 while off: the button then goes away) and only for a lead who agreed to be contacted (the server refuses otherwise). The Hush chat
// itself opens in the app; the web says where to find it.
export const leadChatPath = (lid: string) => `/business/leads/${encodeURIComponent(lid)}/chat`;
export const leadChatError = (e: unknown) => e instanceof ApiError && e.message?.trim() ? e.message : 'The chat could not be opened. Try again.';

export function LeadChatBtn({ lid }: { lid: string }) {
  const [state, setState] = useState<'idle' | 'busy' | 'off' | 'done'>('idle'); const [err, setErr] = useState<string | null>(null);
  if (state === 'off') return null;
  const open = async () => {
    setState('busy'); setErr(null);
    try { await api(leadChatPath(lid), { method: 'POST', body: { module: 'hush' } }); setState('done'); }
    catch (e) { if (e instanceof ApiError && e.status === 404) { setState('off'); return; } setErr(leadChatError(e)); setState('idle'); }
  };
  return <div className="row">
    {state === 'done' ? <span className="small" role="status">Chat started. Open Hush in the LoopVib app to continue.</span>
      : <button className="btn btn--link" disabled={state === 'busy'} aria-busy={state === 'busy'} onClick={open}>Chat with this lead</button>}
    {err && <p className="form-err small" role="alert"><AlertLogo />{err}</p>}
  </div>;
}
