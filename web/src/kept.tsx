/* A form's text stays on this device when the sign-in ends while somebody is writing (features['adworks.autosave'], OFF; rules: draftModel.ts).
   Kept per person, offered for 7 days, never put back by itself; "Sign out" drops it. Never for tax numbers, addresses or people's leads. */
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { draftKey, findDraft, keepDraft } from './draftModel';
import { when } from './api';

/** Whose text is kept: the signed-in person's handle while the switch is on, else null. */
export const Keeping = createContext<string | null>(null);

/** [the offer to show in the form, call this once the text was sent] */
export function useKept<T extends object>(name: string, value: T, put: (v: T) => void): [ReactNode, () => void] {
  const who = useContext(Keeping), key = who ? draftKey(who, `form.${name}`) : null;
  const now = JSON.stringify(value); const [base] = useState(now);
  const [found, setFound] = useState<{ at: number; d: T } | null>(null); const [ready, setReady] = useState<string | null>(null); const gone = useRef('');
  useEffect(() => { if (key) { setFound(findDraft(localStorage, key, JSON.parse(base) as T, Date.now(), false)); setReady(key); } }, [key, base]);
  // Sent text stays in the form until the page changes: it's never kept again. While an offer shows, only new typing replaces what is kept.
  useEffect(() => { if (key && ready === key && now !== gone.current && !(found && now === base)) keepDraft(localStorage, key, base, JSON.parse(now) as T, Date.now()); }, [key, ready, found, base, now]);
  const drop = () => { if (key) try { localStorage.removeItem(key); } catch { /* blocked */ } setFound(null); };
  return [found && key ? <p className="notice" role="status">You have unfinished text from {when(found.at)}. <button type="button" className="btn btn--link" onClick={() => { put(found.d); setFound(null); }}>Continue it</button> <button type="button" className="btn btn--link" onClick={drop}>Start fresh</button></p> : null, () => { gone.current = now; drop(); }];
}
