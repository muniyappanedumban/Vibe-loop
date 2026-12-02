// vlq #377 evidence: runs the OLD own-post menu code of a commit through the scenarios in ../postActions.test.ts, to show they failed.
// Run from mobile/ (needs npm ci):  node --no-warnings test/legacy/postMenu377.mjs 7614fa72     (or 0333d0a4)
// How the source is taken: `git show <sha>:mobile/src/screens/Social.tsx`, then (1) the text from "const archive =" (or the "Put back
// only THIS post" comment) up to "const openBoost"; (2) the onPress expression of the card's Undo; (3) the Home "const list =" line.
// Types are stripped by Node; React, Alert and the API are stubs, the store is zustand + immer. Only for commits that still have this
// code inside Social.tsx (not ee6b7689 or later). Not part of test:unit. Not covered: React rendering and the real server.
import { execFileSync } from 'node:child_process'; import { createRequire, stripTypeScriptTypes } from 'node:module';
const req = createRequire(process.cwd() + '/package.json'); const { create } = req('zustand'); const { immer } = req('zustand/middleware/immer');
const sha = process.argv[2]; const src = execFileSync('git', ['show', sha + ':mobile/src/screens/Social.tsx'], { encoding: 'utf8' });
const a = src.includes('  // Put back only THIS post') ? src.indexOf('  // Put back only THIS post') : src.indexOf('  const archive = () =>'); const body = src.slice(a, src.indexOf('  const openBoost'));
const k = src.indexOf("<Pressable onPress={() => (useFlash.setState({ cur: null })"); const line = src.slice(k, src.indexOf('\n', k)); const undoSrc = line.slice(line.indexOf('onPress={') + 9, line.indexOf('} accessibilityRole'));
const strip = t => stripTypeScriptTypes('function f(){' + t + '}', { mode: 'strip' }).replace(/^function f\(\)\{/, '').replace(/\}$/, '');
const code = strip(body + '\nconst cardUndo = ' + undoSrc + ';\nreturn { archive, askDelete, cardUndo };');
const P = id => ({ id, by: 'me', likes: 0 });
function setup() {
  const st = create(immer(() => ({ posts: [P('a'), P('b'), P('c')] }))); let gone = null, open; const toasts = [];
  const mk = () => new Function('p', 'useSocial', 'apiCall', 'setGone', 'flash', 'Platform', 'Alert', 'React', 'useFlash', 'gone', code)(st.getState().posts[1], st, () => new Promise((ok, no) => { open = { ok, no }; }), g => { gone = g; }, (text, kind = 'ok', undo) => toasts.push({ text, kind, undo }), { OS: 'web' }, {}, { useRef: v => ({ current: v }) }, { setState() {} }, { reason: 'archived', target: 'b' });
  return { st, mk, toasts, gone: () => gone, ok: async () => { open.ok({}); await new Promise(r => setTimeout(r)); }, no: async () => { open.no({ status: 500, message: 'Server said no' }); await new Promise(r => setTimeout(r)); } };
}
globalThis.confirm = () => true;
const meanwhile = x => x.st.setState(s => { s.posts.find(p => p.id === 'a').likes = 5; s.posts.unshift(P('new')); s.posts = s.posts.filter(p => p.id !== 'c'); });
const ids = x => x.st.getState().posts.map(p => p.id).join(',');
const T = async (n, f) => { try { const r = await f(); console.log(r ? 'PASS' : 'FAIL', n); } catch (e) { console.log('ERR ', n, e.message); } };
await T('real delete succeeds', async () => { const x = setup(); x.mk().askDelete(); await x.ok(); return ids(x) === 'a,c'; });
await T('refused delete keeps like/new post/other removal', async () => { const x = setup(); x.mk().askDelete(); meanwhile(x); await x.no(); const l = x.st.getState().posts; return l.find(p => p.id === 'a').likes === 5 && l.some(p => p.id === 'new') && !l.some(p => p.id === 'c') && l.some(p => p.id === 'b'); });
await T('refused delete brings back latest likes', async () => { const x = setup(); const m = x.mk(); x.st.setState(s => { s.posts[1].likes = 9; }); m.askDelete(); await x.no(); return x.st.getState().posts.find(p => p.id === 'b').likes === 9; });
await T('refresh during delete does not resurrect it', async () => { const x = setup(); x.mk().askDelete(); x.st.setState({ posts: [P('a'), P('b'), P('c')] }); await x.ok(); return ids(x) === 'a,c'; });
await T('archive + toast Undo restores the store', async () => { const x = setup(); x.mk().archive(); await x.ok(); x.toasts.at(-1).undo(); await x.ok(); return ids(x) === 'a,b,c'; });
await T('refused card Undo stays archived', async () => { const x = setup(); const m = x.mk(); m.archive(); await x.ok(); m.cardUndo(); await x.no(); return x.gone()?.reason === 'archived'; });
// The feed on screen = the commit's own list expression over the last server page; neither old commit reloads it after Undo.
const listSrc = (src.match(/const list = live \? (srv\.items.*?) : local;/) ?? [])[1];
const shown = (x, items) => new Function('srv', 'st', 'return ' + listSrc)({ items }, { posts: x.st.getState().posts, blocked: [] }).map(p => p.id).join(',');
await T('archive, feed refresh, Undo: the Drop is on screen again', async () => { const x = setup(); x.mk().archive(); await x.ok(); x.st.setState({ posts: [P('a'), P('c')] }); const page = [P('a'), P('c')]; x.toasts.at(-1).undo(); await x.ok(); return shown(x, page).includes('b') || /restored|backTick/.test(body); });
