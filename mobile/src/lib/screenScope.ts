import React from 'react';
import { closing, scope } from './accountScope';
/** Second layer behind closeScreens, for a screen that is unmounted only after the account has changed (it took too long): whatever its cleanups send is
 *  refused by call() and rtSend(). React runs the cleanups of a removed tree in order, so the two marks enclose those of the screen (test/screenScope.test.ts). */
function Mark({ begin }: { begin: boolean }) {
  const mine = React.useRef(scope()).current; const set = () => { closing.by = begin ? mine : null; };
  React.useLayoutEffect(() => set, []); React.useEffect(() => set, []);
  return null;
}
export const scoped = (Comp: React.ComponentType<any>): React.ComponentType<any> => {
  const Scoped = (props: any) => React.createElement(React.Fragment, null, React.createElement(Mark, { begin: true }), React.createElement(Comp, props), React.createElement(Mark, { begin: false }));
  return Scoped;
};
