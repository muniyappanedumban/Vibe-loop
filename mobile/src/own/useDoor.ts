import { useEffect, useState } from 'react';
import { doorOf, type Way } from './door';

/** null while asking, and when there is no such app here: then no button is drawn. */
export function useDoor(way: Way, on: boolean) {
  const [a, setA] = useState<Awaited<ReturnType<typeof doorOf>>>(null);
  useEffect(() => { if (!on) { setA(null); return; } let live = true; doorOf(way).then(x => { if (live) setA(x); }).catch(() => {}); return () => { live = false; }; }, [way, on]);
  return a;
}
