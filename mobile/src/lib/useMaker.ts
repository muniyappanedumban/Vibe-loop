// What the maker allows this person (GET /maker): one read for the design maker, the story maker and "Make from a link".
import { useCallback, useEffect, useState } from 'react';
import { call } from './api';
import { t as $t } from './config';
import type { MakerState } from './maker';

/** st: undefined while being read, null when it is switched off (404 or 403) or could not be read; then `no` says why. */
export function useMaker() {
  const [st, setSt] = useState<MakerState | null | undefined>(undefined), [no, setNo] = useState<string | null>(null);
  const read = useCallback(() => { setSt(undefined); setNo(null);
    call<MakerState>('GET', '/maker').then(setSt).catch((e: any) => { setSt(null); setNo(e?.status === 404 || e?.status === 403 ? null : e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again.")); }); }, []);
  useEffect(read, [read]);
  return { st, setSt, no, read };
}
