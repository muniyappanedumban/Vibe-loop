// A page asks again when a filter, a tab or a word changes, and the first answer may come after the second: slow network, two fast taps.
// Then the list of the filter chosen before stood under the filter chosen now (about 35 pages, 26 Dec). Only the answer to the newest question is taken;
// also not one for another account, or for a page that was left. lib/useGet does the same for a page with one plain question.
import { useEffect, useRef } from 'react';
import { same, scope } from './accountScope';
export function newest(who: () => unknown = scope, still: (w: any) => boolean = same) {
  let turn = 0;
  return {
    ask<X>(question: Promise<X>, take: (x: X) => void, fail: (e: any) => void = () => {}): Promise<void> {
      const mine = ++turn, w = who(), wanted = () => mine === turn && still(w);
      return question.then(x => { if (wanted()) take(x); }).catch(e => { if (wanted()) fail(e); });
    },
    leave() { turn++; },
  };
}
/** const ask = useNewest(); … ask(call('GET', path), setD, e => setErr(e.message)). One for each thing a page loads: two things asked through the same one push each other out. */
export function useNewest() {
  const n = useRef<ReturnType<typeof newest> | null>(null); if (!n.current) n.current = newest();
  useEffect(() => () => { n.current?.leave(); }, []); return n.current.ask;
}
