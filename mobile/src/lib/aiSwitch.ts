// AI features of the signed-in person: GET /me/ai and PUT /me/ai. What is shown is the server's answer for this very account, never what was tapped and never the phone's store
// (an older app's echo of "off" may have changed it elsewhere). Not known = not shown as on, and nothing is offered that needs it.
import { useCallback, useEffect, useRef, useState } from 'react';
import { call, online, useSession } from './api';
import { Ai, Call, readAi, visits, writeAi } from './aiRules';

const visit = visits(() => useSession.getState().activeId, f => { useSession.subscribe(f); });

/** For the settings row and for whatever offers something made by AI. */
export function useAi(): { ai: Ai; busy: boolean; set: (on: boolean) => Promise<string | null>; load: () => void } {
  const me = useSession(s => s.activeId); const [v, setV] = useState<{ of: string | null; ai: Ai }>({ of: null, ai: { state: 'loading' } }); const [busy, setBusy] = useState(false); const turn = useRef(0); const lock = useRef(false);
  const load = useCallback(() => { const t = ++turn.current; if (!online()) { setV({ of: me, ai: { state: 'unknown', say: 'Sign in to see whether AI features are on.' } }); return; } readAi(call as Call).then(ai => { if (t === turn.current) setV({ of: me, ai }); }); }, [me]);
  useEffect(() => { load(); return () => { turn.current++; }; }, [load]);
  const set = async (on: boolean): Promise<string | null> => {
    if (lock.current || !online()) return null; lock.current = true; setBusy(true); const t = ++turn.current; const mine = visit();
    try { const r = await writeAi(call as Call, on, () => call('PUT', '/settings', { aiEnabled: false }), mine); if (r.gone || t !== turn.current) return null; setV({ of: me, ai: { state: r.state, say: r.say } }); return r.failed ?? null; }
    finally { lock.current = false; setBusy(false); }
  };
  return { ai: v.of === me ? v.ai : { state: 'loading' }, busy, set, load };
}
