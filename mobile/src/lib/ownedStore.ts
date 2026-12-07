import { onEnter, scope } from './accountScope';
import { withoutOldDemo } from './oldDemo';
/** A saved store that belongs to one account carries its owner. Read back from disk it is taken only if it is the active account's, in whatever
 *  order the session and the stores come back. Saved by an older build: no owner, taken as before. */
export function owned<S extends object>(reset: () => void) {
  let readOwner: string | null | undefined;
  onEnter(id => { if (readOwner && readOwner !== id) reset(); readOwner = undefined; });   // the store was read before anyone knew whose turn it is
  return {
    partialize: (s: S): any => ({ ...s, __owner: scope().account }),
    merge: (p: any, cur: S): S => { if (!p) return cur; const { __owner, ...rest } = p; const a = scope().account; if (__owner && a && __owner !== a) return cur; readOwner = a ? undefined : __owner; return { ...cur, ...withoutOldDemo(rest) }; },
  };
}
