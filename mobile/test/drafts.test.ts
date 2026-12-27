// Drafts and per-person hiding live on the phone, per account, and go when sent or when the person says so (owner 27/28 Dec).
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { registerHooks } from 'node:module';
const js = (s: string) => 'data:text/javascript,' + encodeURIComponent(s);
const FAKE: Record<string, string> = {
  '@react-native-async-storage/async-storage': js('const m = new Map(); export default { getItem: async k => m.get(k) ?? null, setItem: async (k, v) => { m.set(k, v); }, removeItem: async k => { m.delete(k); } };'),
  'react': js('export const useEffect = () => {}; export const useRef = v => ({ current: v });'),
  'zustand': js('export const create = f => { let s = f(); const h = sel => sel ? sel(s) : s; h.getState = () => s; h.setState = p => { s = { ...s, ...(typeof p === "function" ? p(s) : p) }; }; return h; };'),
};
registerHooks({ resolve: (s, c, next) => (FAKE[s] ? { url: FAKE[s], shortCircuit: true } : s.endsWith('/api') ? { url: js('export const useSession = { getState: () => ({ activeId: globalThis.who }) };'), shortCircuit: true } : next(s, c)) });
const g = globalThis as any; g.who = 'u1';
const D = await import('../src/lib/draft.ts'); const H = await import('../src/lib/mineHide.ts');
test('a draft comes back for the same account only, and goes when dropped', async () => {
  await D.saveDraft('driverJoin', { pin: '635001', name: 'A' }); assert.deepEqual(await D.loadDraft('driverJoin'), { pin: '635001', name: 'A' });
  g.who = 'u2'; assert.equal(await D.loadDraft('driverJoin'), null); g.who = 'u1';
  await D.dropDraft('driverJoin'); assert.equal(await D.loadDraft('driverJoin'), null);
});
test('hiding is per account and can be undone', async () => {
  await H.loadHidden(); assert.equal(H.useMineHidden('me3d'), false);
  await H.setHidden('me3d', true); assert.equal(H.useMineHidden('me3d'), true); assert.equal(H.useMineHidden(undefined), false);
  g.who = 'u2'; await H.loadHidden(); assert.equal(H.useMineHidden('me3d'), false); g.who = 'u1'; await H.loadHidden(); assert.equal(H.useMineHidden('me3d'), true);
  await H.setHidden('me3d', false); assert.equal(H.useMineHidden('me3d'), false);
});
