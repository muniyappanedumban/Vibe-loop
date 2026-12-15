// Is RAJI on for this person? The admin's switch is asked first (asked = features.raji01); this is their own switch (GET /raji/status).
import { useEffect, useState } from 'react';
import { call } from './api';

export const isMine = (r: { on: boolean; mine?: boolean }): boolean => r.on && r.mine !== false;
export function useRajiMine(asked: boolean): boolean {
  const [mine, setMine] = useState(false);
  useEffect(() => { let live = true; if (asked) call<{ on: boolean; mine?: boolean }>('GET', '/raji/status').then(r => { if (live) setMine(isMine(r)); }).catch(() => {}); return () => { live = false; }; }, [asked]);
  return asked && mine;
}
