// R72 Leaving, the pure part (test/leaving.test.ts). The hook and the wrapper are in motionEvent.tsx.
export const LEAVE_MS = 200;
/** Pure: what leave() does. Tested in test/leaving.test.ts. */
export function leaveStep(on: boolean, id: string, act: () => unknown, mark: (id: string, going: boolean) => void, wait: (f: () => void, ms: number) => void): Promise<void> {
  if (!on) return Promise.resolve(act()).then(() => {});
  mark(id, true);
  return new Promise<void>(done => wait(() => { Promise.resolve().then(act).catch(() => {}).finally(() => { mark(id, false); done(); }); }, LEAVE_MS));
}
