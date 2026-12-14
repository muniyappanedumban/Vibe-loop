import { useEffect, useState } from 'react';
import { Platform } from 'react-native';
import { disk } from './sealed/keep';
import { lasting } from './keyWrap';
import { canKeepKeys } from './webKeys';
let asked: Promise<boolean> | null = null;   // once per page: the answer doesn't change while it is open
/** Whether this browser can keep a chat key safely; null while it is being checked, and in the phone app. */
export function useWebKeys(on: boolean): boolean | null {
  const [ok, setOk] = useState<boolean | null>(null);
  useEffect(() => { if (!on || Platform.OS !== 'web') return; let live = true; (asked ??= canKeepKeys(disk, lasting())).then(x => { if (live) setOk(x); }); return () => { live = false; }; }, [on]);
  return ok;
}
