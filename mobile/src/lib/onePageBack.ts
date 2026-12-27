// Back closes the page that asked for it, never another one. Many pages close themselves a moment after "Saved" (a timer of 0.6 to 1.2 s). Whoever
// pressed Back in that moment lost two pages instead of one, and a Story that ran out under a chat closed the chat. One rule for every page of the stack:
//   the page is on top       → it closes, as always
//   it lies under another    → it goes away by itself; what the person is looking at stays
//   it is closed already     → nothing happens (nor does a late "replace" put a page in the place of another)
// And there is one Home of each side in the stack: going Home goes back to it. A second Home on top of the first kept every page below it alive, and
// Back then opened the post that was already sent.
// Tabs and the phone's own Back key ask without being a page of this stack: untouched. Pure (test/onePageBack.test.ts); used by <Stack.Navigator UNSTABLE_router>.
type Route = { key: string }; type State = { key: string; index: number; routes: Route[] };
type Action = { type: string; source?: string; target?: string; payload?: any };
type Router = { getStateForAction: (state: any, action: any, options: any) => any };

const HOMES = new Set(['Main', 'ChatMain']);
const KEEP = 400;      // names of closed pages kept in mind
export function onePageBack(own: Router): Router {
  const known = new Set<string>();
  const learn = (s: State) => { for (const r of s.routes) if (!known.has(r.key)) { known.add(r.key); if (known.size > KEEP) known.delete(known.values().next().value as string); } };
  return {
    getStateForAction(state: State, action: Action, options: unknown) {
      learn(state);
      const from = action.source;
      if (from && !action.target && (action.type === 'GO_BACK' || action.type === 'REPLACE')) {
        const at = state.routes.findIndex(r => r.key === from);
        if (at < 0 && known.has(from)) return state;
        if (at > 0 && at < state.index && action.type === 'GO_BACK') return own.getStateForAction(state, { ...action, target: state.key }, options);
      }
      if (action.type === 'NAVIGATE' && HOMES.has(action.payload?.name)) return own.getStateForAction(state, { ...action, payload: { ...action.payload, pop: true } }, options);
      return own.getStateForAction(state, action, options);
    },
  };
}
