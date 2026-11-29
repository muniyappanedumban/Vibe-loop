// @ts-nocheck
// The real vault gate and the real vault store in a browser; everything around them is stubbed. Run: node test/vault-gate/run.mjs
import nacl from 'tweetnacl'; import { decodeUTF8, encodeBase64 } from 'tweetnacl-util';
import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { flushSync } from 'react-dom';
import { VaultGate, useCovered, withVault } from '../../src/components/VaultGate';
import { gate } from '../../src/components/Gate';
import { useVault, vaultNow } from '../../src/chat/vault';
import { callRang, chatMayLoad } from '../../src/lib/vaultState';
import { useSession, useChat, calls, disk, io, flags } from './stubs';
import { AppState, backs, dismissed } from './rn';
const out: string[] = []; const ok = (n: string, c: any) => out.push((c ? 'PASS ' : 'FAIL ') + n); const tick = (ms = 40) => new Promise(r => setTimeout(r, ms));
let mounts = 0, unmounts = 0, covered: boolean | null = null, setDraft: any, draft = '';
const Chat = () => { const [d, s] = useState(''); setDraft = s; draft = d; covered = useCovered(); useEffect(() => { mounts++; return () => { unmounts++; }; }, []); return <div id="chat">SECRET {d}<input id="fld" /></div>; };
const V = useVault; const el = document.getElementById('r')!; let root = createRoot(el); const nav = { isFocused: () => true, canGoBack: () => true, goBack: () => calls.push('back') };
const show = async (params: any, screen = 'ChatRoom') => { flushSync(() => root.render(<VaultGate screen={screen} params={params} navigation={nav}><Chat /></VaultGate>)); await tick(); };
const fresh = async () => { flushSync(() => root.unmount()); root = createRoot(el); mounts = unmounts = 0; calls.length = 0; };
const U = async (p: string) => { const r = await V.getState().unlock(p); flushSync(() => {}); await tick(); return r; };
const has = (t: string) => el.innerText.includes(t) || el.textContent!.includes(t); const K = (a: string) => 'vibeloop.vault.v2.' + a;
(async () => { try {
  await tick(); ok('starts ready with no vault', V.getState().ready && !V.getState().saved);
  await V.getState().setPins('111111', '222222'); ok('a new PIN is stored slow from the start', JSON.parse(disk[K('A')]).kdf?.rounds >= 2000); await V.getState().hide('cv_v'); ok('stored under this account only', JSON.parse(disk[K('A')]).ids.join() === 'cv_v' && !disk['vibeloop.vault.v1']);
  V.getState().lock(); await show({ id: 'cv_v' }); ok('locked: pad shown', has('Enter Vault PIN')); ok('locked: chat never mounted, nothing loaded or read', mounts === 0 && calls.length === 0 && !has('SECRET')); ok('store may not load it', !chatMayLoad('cv_v') && chatMayLoad('cv_a'));
  await U('222222'); await tick(); ok('decoy: looks missing, never mounted, no pad', has('missing Chat') && !has('Enter Vault PIN') && mounts === 0 && !chatMayLoad('cv_v'));
  flushSync(() => V.getState().lock()); await U('999999'); await tick(); ok('wrong PIN stays locked', mounts === 0 && V.getState().open === null);
  await U('111111'); await tick(); ok('real PIN: chat mounted once, visible', mounts === 1 && has('SECRET') && covered === false && !el.querySelector('[data-hidden]'));
  flushSync(() => setDraft('half a message')); calls.length = 0; flushSync(() => AppState.emit('inactive')); await tick();
  ok('picker or leaving: covered, NOT unmounted, draft kept', unmounts === 0 && draft === 'half a message' && has('Enter Vault PIN')); ok('under the cover: invisible, untouchable, hidden from screen readers', (() => { const h = el.querySelector('[data-hidden]') as any; return h && h.dataset.hidden === 'no-hide-descendants' && h.style.opacity === '0' && h.style.pointerEvents === 'none' && h.getAttribute('aria-hidden') === 'true'; })());
  ok('pop-ups and players are told', covered === true); ok('keyboard put away', dismissed.n > 0); ok('nothing loaded or read while covered', calls.length === 0 && !chatMayLoad('cv_v'));
  ok('Android back belongs to the pad', backs.length === 1 && backs[0]() === true && calls.includes('back')); calls.length = 0;
  flushSync(() => AppState.emit('active')); await tick(); ok('coming back does not unlock', covered === true);
  await U('111111'); await tick(); ok('after the PIN: same screen, same draft, then refreshed', mounts === 1 && draft === 'half a message' && covered === false && calls.join() === 'open cv_v,read cv_v'); ok('back handler released', backs.length === 0);
  flushSync(() => AppState.emit('inactive')); await U('222222'); await tick(); ok('decoy after a real visit: missing, content still hidden', has('missing Chat') && (el.querySelector('[data-hidden]') as any)?.style.opacity === '0'); flushSync(() => V.getState().lock());
  await fresh(); await show({ convId: 'cv_a' }); ok('another chat opens normally while locked', mounts === 1 && has('SECRET')); await show({ convId: 'cv_v' }); ok('same screen given a vault chat: covered, pad, not loaded', has('Enter Vault PIN') && !calls.some(c => /cv_v/.test(c)) && unmounts === 1);
  await fresh(); await show({ url: '/m', msgId: 'm1' }, 'SnapView'); ok('SnapView with only a message id: pad', mounts === 0 && has('Enter Vault PIN'));
  await fresh(); await show({ convId: 'cv_v', ring: 1 }, 'GroupCall'); ok('a link to a call nobody started: pad', mounts === 0 && has('Enter Vault PIN')); await fresh(); callRang('cv_v'); await show({ convId: 'cv_v' }, 'GroupCall'); ok('a real call still rings', mounts === 1);
  await fresh(); flags.on = false; await show({ id: 'cv_v' }); ok('admin switch off: as today', mounts === 1); flags.on = true;
  // ---- the real gate(): a screen, or a server layout in its place, is never on screen before the PIN
  { let made = 0; const X = () => { useEffect(() => { made++; }, []); return <div>RAWSCREEN</div>; }; const G = gate('ChatRoom', X); const GC = gate('Call', X); const go2 = async (C: any, id: string) => { await fresh(); made = 0; flushSync(() => root.render(<C route={{ params: { id } }} navigation={nav} />)); await tick(); };
    for (const b of [null, { spec: { sections: [] } }]) { const what = b ? 'server layout' : 'screen'; flags.bp = b; V.getState().lock();
      await go2(G, 'cv_v'); ok('gate() locked, ' + what + ': not mounted, pad', made === 0 && !has('RAWSCREEN') && !has('LAYOUT') && has('Enter Vault PIN'));
      await U('222222'); ok('gate() decoy, ' + what + ': missing', made === 0 && !has('RAWSCREEN') && !has('LAYOUT') && has('missing')); V.getState().lock();
      await go2(G, 'cv_a'); ok('gate() another chat, ' + what + ': shown', b ? has('LAYOUT') && made === 0 : made === 1); await U('111111'); await go2(G, 'cv_v'); ok('gate() real PIN, ' + what + ': shown', b ? has('LAYOUT') : made === 1); V.getState().lock(); }
    flags.bp = null; await go2(GC, 'cv_v'); ok('gate() a call rings', made === 1); flags.screens = { ChatRoom: false }; await go2(G, 'cv_a'); ok('gate() switched off: notice, not the screen', made === 0 && has('turned off')); flags.screens = {}; }
  // ---- screens gated at their export
  { let made = 0, gone = 0, cov: any; const X = () => { cov = useCovered(); useEffect(() => { made++; return () => { gone++; }; }, []); return <div>RAWSCREEN</div>; }; const W = withVault('ChatRoom', X); const G = gate('ChatRoom', W);
    const put = async (n: any) => { await fresh(); made = gone = 0; flushSync(() => root.render(n)); await tick(); }; const pads = () => el.textContent!.split('Enter Vault PIN').length - 1; const p = { params: { id: 'cv_v' } };
    V.getState().lock(); await put(<W route={p} navigation={nav} />); ok('export gate alone, locked: pad, not mounted', made === 0 && pads() === 1); await U('222222'); ok('export gate alone, decoy: missing', made === 0 && has('missing')); V.getState().lock();
    await put(<G route={p} navigation={nav} />); ok('twice, locked: one pad', made === 0 && pads() === 1); await U('111111'); ok('twice, real PIN: shown once', made === 1 && has('RAWSCREEN')); calls.length = 0; flushSync(() => AppState.emit('inactive')); await tick(); ok('twice, left: one pad, kept, told it is covered', pads() === 1 && gone === 0 && cov === true && backs.length === 1); await U('111111'); ok('twice, back: refreshed once', gone === 0 && cov === false && calls.join() === 'open cv_v,read cv_v'); V.getState().lock();
    for (const [n, o] of [['another chat', { screen: 'ChatRoom', params: { id: 'cv_a' } }], ['no parameters', { screen: 'ChatRoom' }], ['a call', { screen: 'Call', params: p.params }], ['another screen', { screen: 'Pacts', params: {} }]] as any) { await put(<VaultGate {...o} navigation={nav}><W route={p} navigation={nav} /></VaultGate>); ok('inside a gate for ' + n + ': still asks', made === 0 && pads() === 1); }
    await put(<VaultGate screen="ChatRoom" params={{ id: 'cv_v' }} navigation={nav}><W route={p} navigation={nav} /></VaultGate>); ok('inside a split view with its own gate: one pad', made === 0 && pads() === 1); }
  // ---- review fixes
  const { Platform } = await import('./rn'); (Platform as any).OS = 'ios';
  V.getState().lock(); await U('111111'); await fresh(); await show({ id: 'cv_v' }); (Platform as any).OS = 'web'; (window as any).fld.focus(); const had = document.activeElement === (window as any).fld; flushSync(() => V.getState().lock()); await tick();
  ok('web: covered field loses the cursor and is inert', had && document.activeElement !== (window as any).fld && !!el.querySelector('[inert] #fld')); (window as any).fld.focus(); ok('web: it cannot be focused again', document.activeElement !== (window as any).fld);
  (Platform as any).OS = 'ios';  await U('111111'); (Platform as any).OS = 'web'; flushSync(() => root.render(<VaultGate screen="ChatRoom" params={{ id: 'cv_v' }} navigation={nav}><Chat /></VaultGate>)); await tick(); (Platform as any).OS = 'ios';
  await fresh(); await show({ id: 'cv_v' }); flushSync(() => setDraft('keep me')); await V.getState().unhide('cv_v'); await tick(); ok('un-hiding the open chat keeps it and its draft', unmounts === 0 && draft === 'keep me'); await V.getState().hide('cv_v');
  V.getState().lock(); await fresh(); await show({ msgId: 'unknown' }, 'SnapView'); ok('SnapView nobody can name: missing', mounts === 0 && has('missing'));
  // ---- wrong PINs
  const TK = K('A') + '.tries'; const n = () => JSON.parse(disk[TK]).n; disk[TK] = JSON.stringify({ n: 0, at: 0, until: 0 });
  const w = await U('000000'); ok('a wrong PIN is counted in storage', w.text === 'Wrong PIN' && n() === 1); await U('222222'); ok('the decoy does not clear the count', V.getState().open === 'decoy' && n() === 1); V.getState().lock(); await U('111111'); ok('nor does the real PIN: they cannot be told apart', V.getState().open === 'real' && n() === 1); V.getState().lock();
  for (let i = 0; i < 3; i++) await U('000000'); const five = await U('000000'); ok('the fifth starts a wait', /Try again in 30 seconds/.test(five.text)); const a1 = await U('111111'), d1 = await U('222222'); ok('during it real and decoy get the same answer and nothing opens', !a1.ok && /Too many/.test(a1.text) && a1.text.replace(/\d+/, '') === d1.text.replace(/\d+/, '') && V.getState().open === null && n() === 5);
  const now = Date.now; Date.now = () => now() + 40_000; const a2 = await U('111111'); ok('moving the clock forward does not end it while the app runs', !a2.ok); Date.now = now;
  const V2 = JSON.stringify({ n: 0, at: 0, until: 0 }); disk[TK] = V2; ok('held wait is kept in memory too', !(await U('111111')).ok); const pn = performance.now.bind(performance); (performance as any).now = () => pn() + 3600_000;
  io.failWrite = true; const fw = await U('111111'); ok('count cannot be saved: not checked', !fw.ok && V.getState().open === null && /save/.test(fw.text)); io.failWrite = false; io.fail = true; const fr = await U('111111'); ok('count cannot be read: not checked', !fr.ok && /read/.test(fr.text)); io.fail = false;
  const p1 = V.getState().unlock('111111'); AppState.emit('inactive'); const left = await p1; ok('leaving the app during the check: stays locked', !left.ok && V.getState().open === null && n() === 0);
  const both = await Promise.all([V.getState().unlock('000000'), V.getState().unlock('000000')]); ok('two at once: one is checked', n() === 1 && both[1].text === 'Checking…');
  disk[TK] = '{"n":"x"}'; ok('a damaged count is a wait, not a fresh start', !(await U('111111')).ok); disk[TK] = V2;
  // ---- slower hash
  ok('new PINs: slow hash, rounds stored', JSON.parse(disk[K('A')]).kdf.rounds >= 2000); const fastH = (p: string) => encodeBase64(nacl.hash(decodeUTF8('s:' + p)));
  for (const p of ['111111', '222222']) { disk[K('A')] = JSON.stringify({ salt: 's', pin: fastH('111111'), decoy: fastH('222222'), ids: ['cv_v'] }); useSession.setState({ activeId: 'Z' }); await tick(); useSession.setState({ activeId: 'A' }); await tick(); const r = await U(p); for (let i = 0; i < 100 && !JSON.parse(disk[K('A')]).kdf; i++) await tick(50); const sv = JSON.parse(disk[K('A')]); ok('old hash, entered ' + p + ': opens, and both PINs are upgraded at once', r.ok && sv.kdf && sv.pin !== fastH('111111') && sv.decoy !== fastH('222222') && sv.ids.join() === 'cv_v'); V.getState().lock(); ok('  both still work', (await U('111111')).ok && V.getState().open === 'real' && (V.getState().lock(), await U('222222')).ok && (V.getState().open as any) === 'decoy'); V.getState().lock(); }
  (performance as any).now = pn; V.getState().lock();
  // ---- storage
  await fresh(); io.failWrite = true; let threw = false; await V.getState().unhide('cv_v').catch(() => { threw = true; }); ok('a failed save changes nothing', threw && vaultNow().ids.join() === 'cv_v'); io.failWrite = false;
  const before = JSON.stringify(disk); io.fail = true; useSession.setState({ activeId: 'B' }); await tick(); ok('unreadable storage: not ready, error shown, nothing written', !V.getState().ready && V.getState().error && JSON.stringify(disk) === before);
  await show({ id: 'cv_a' }); ok('unreadable: every chat stays closed', mounts === 0 && has('couldn’t be read')); ok('unreadable: may not load', !chatMayLoad('cv_a')); await fresh(); await show({ id: 'post1' }, 'PostDetail'); ok('unreadable: other screens work', mounts === 1);
  threw = false; await V.getState().setPins('333333').catch(() => { threw = true; }); ok('unreadable: a new PIN cannot overwrite the list', threw && JSON.stringify(disk) === before); threw = false; await V.getState().hide('cv_a').catch(() => { threw = true; }); ok('unreadable: hide refuses', threw);
  io.fail = false; await V.getState().load(); await tick(); ok('retry works', V.getState().ready && !V.getState().error); ok('account B does not see A\'s vault', !V.getState().saved && vaultNow().ids.length === 0);
  useSession.setState({ activeId: 'A' }); await tick(); ok('back on A: its list, locked', vaultNow().ids.join() === 'cv_v' && V.getState().open === null);
  let go: any; io.wait = new Promise(r => { go = r; }); useSession.setState({ activeId: 'B' }); await tick(10); ok('while switching: closed', !vaultNow().ready && !chatMayLoad('cv_a')); useSession.setState({ activeId: 'A' }); go(); io.wait = null; await tick(); ok('account changed while reading: ends on the right list', V.getState().account === 'A' && vaultNow().ready && vaultNow().ids.join() === 'cv_v');
  // ---- old shared list
  disk['vibeloop.vault.v1'] = JSON.stringify({ salt: 's', pin: 'x', ids: ['cv_c1', 'cv_d1'] }); useChat.setState({ convs: [{ id: 'cv_c1' }] }); useSession.setState({ activeId: 'C' }); await tick(); ok('old list: used by an account it belongs to', V.getState().saved?.pin === 'x' && vaultNow().ids.join() === 'cv_c1,cv_d1');
  await V.getState().unhide('cv_c1'); ok('first change copies every entry, the old list is untouched', JSON.parse(disk[K('C')]).ids.join() === 'cv_d1' && JSON.parse(disk['vibeloop.vault.v1']).ids.join() === 'cv_c1,cv_d1');
  useChat.setState({ convs: [{ id: 'cv_d1' }] }); useSession.setState({ activeId: 'D' }); await tick(); ok('the second account still has its entry', vaultNow().ids.includes('cv_d1') && V.getState().saved?.pin === 'x');
  useChat.setState({ convs: [{ id: 'cv_e' }] }); useSession.setState({ activeId: 'E' }); await tick(); ok('an unrelated account has no vault but hides nothing of its own', !V.getState().saved && chatMayLoad('cv_e'));
  useChat.setState({ convs: [{ id: 'cv_d1' }] }); useSession.setState({ activeId: 'D' }); await tick(); await V.getState().reset(); await tick(); ok('reset: gone for this account, not brought back, old list kept', !V.getState().saved && vaultNow().ids.length === 0 && JSON.parse(disk['vibeloop.vault.v1']).ids.length === 2); await V.getState().load(); ok('still gone after a reload', !V.getState().saved);
} catch (e: any) { out.push('FAIL crashed ' + e.stack); } document.getElementById('o')!.textContent = out.join('\n') + '\nDONE'; })();
