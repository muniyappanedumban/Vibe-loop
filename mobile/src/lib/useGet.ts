// One server read for a screen: the newest question wins, and an answer for another account or a closed screen is dropped.
import { useCallback, useEffect, useRef, useState } from 'react';
import { call } from './api';
import { same, scope } from './accountScope';
import { usePulled } from './usePulled';
export function useGet<T>(path: string | null) {
  const [d, setD] = useState<T | null>(null); const [err, setErr] = useState<string | null>(null); const turn = useRef(0);
  const load = useCallback((): Promise<void> => {
    const mine = ++turn.current, who = scope(), wanted = () => mine === turn.current && same(who); if (!path) return Promise.resolve();
    return call<T>('GET', path).then(r => { if (wanted()) { setErr(null); setD(r); } }).catch(e => { if (wanted()) setErr(e?.message || 'Could not load'); });
  }, [path]);
  useEffect(() => { setD(null); setErr(null); load(); return () => { turn.current++; }; }, [load]);
  usePulled(load); return { d, setD, err, load };
}
