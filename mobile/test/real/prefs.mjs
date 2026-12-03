// node test/real/prefs.mjs : the settings backup (curated 020) with the real stores and the real lock. Exit 1 on any failure.
import './hooks.mjs';
import assert from 'node:assert/strict';
globalThis.__DEV__ = true; const at = p => new URL('../../src/' + p, import.meta.url).href;
globalThis.fetch = async () => { throw new TypeError('offline'); }; globalThis.WebSocket = class { close() {} send() {} };
const api = await import(at('lib/api.ts')); const { useConfig } = await import(at('lib/config.ts')); const { useComfort } = await import(at('lib/comfort.ts')); const { useTabPrefs } = await import(at('lib/tabPrefs.ts'));
const { useMojiFavs } = await import(at('lib/mojiFavs.ts')); const { useMotionPick } = await import(at('lib/motionPick.ts')); const { scope } = await import(at('lib/accountScope.ts')); const { holdCall } = await import(at('lib/guard.ts'));
const B = await import(at('lib/prefsBackup.ts')); const { lock } = await import(at('chat/backup.ts')); const { useUploadQuality } = await import(at('lib/uploadQuality.ts')); const { useVibeLite } = await import(at('lib/vibeLite.ts'));
const PASS = 'correct horse battery'; let set = null, restarts = 0;
B.looks.get = async () => ({ text: 'l', contrast: true, modes: null, keyboard: 'dark', design: 'aura', wallpaper: 'personal:file:///me.jpg' }); B.looks.set = async p => { set = p; }; B.looks.restart = () => { restarts++; };
const sw = on => useConfig.setState(s => ({ cfg: { ...s.cfg, features: { ...s.cfg.features, prefsBackup: on } } }));
await api.saveAccountToken({ id: 'A', handle: '@A', name: 'Asha', hue: 1 }, 'tokA'); await new Promise(r => setTimeout(r, 50));
let bad = 0; const t = async (n, f) => { set = null; restarts = 0; try { await f(); console.log('PASS', n); } catch (e) { bad++; console.log('FAIL', n, e.message); } };
sw(true); useComfort.getState().set({ plain: true }); useMotionPick.getState().set('chat', 'off'); useTabPrefs.getState().set({ order: ['Home'], hidden: ['Flicks'] }); useMojiFavs.setState({ by: { A: [5] } });
const file = await B.makePrefsFile(PASS); let got;
await t('the file shows nothing without the passphrase, and holds no account, token or photo', async () => {
  for (const w of ['Flicks', 'aura', 'tokA', 'Asha']) assert.ok(!file.includes(w), w); got = await B.openPrefsFile(file, PASS); const s = JSON.stringify(got); for (const w of ['tokA', 'Asha', '@A', 'me.jpg']) assert.ok(!s.includes(w), w); assert.equal(got.comfort.text, 'l');
});
await t('a wrong passphrase, a changed file, a chat backup and a huge file are refused', async () => {
  await assert.rejects(B.openPrefsFile(file, 'wrong horse battery'), /Wrong passphrase/); const f = JSON.parse(file); f.box = (f.box[0] === 'A' ? 'B' : 'A') + f.box.slice(1); await assert.rejects(B.openPrefsFile(JSON.stringify(f), PASS), /Wrong passphrase/);
  await assert.rejects(B.openPrefsFile(await lock({ app: 'vibeloop-hush', v: 1, madeAt: 1, convs: [] }, PASS), PASS), /not a VibeLoop settings backup/); const chat = JSON.parse(await lock({ app: 'vibeloop-hush', v: 1, madeAt: 1, convs: [] }, PASS)); chat.format = 'vibeloop-settings-backup'; await assert.rejects(B.openPrefsFile(JSON.stringify(chat), PASS), /not a VibeLoop settings backup/);
  await assert.rejects(B.openPrefsFile('x'.repeat(100_001), PASS), /not a VibeLoop settings backup/);
});
await t('used on another phone: settings are back, favourites are added, one restart', async () => {
  useComfort.getState().set({ plain: false }); useMotionPick.getState().set('chat', 'on'); useTabPrefs.getState().reset(); useMojiFavs.setState({ by: { A: [7], B: [8] } });
  await B.applyPrefs(got, scope()); assert.equal(useComfort.getState().plain, true); assert.equal(useMotionPick.getState().by.A.chat, 'off'); assert.deepEqual(useTabPrefs.getState().hidden, ['Flicks']);
  assert.deepEqual(useMojiFavs.getState().by, { A: [7, 5], B: [8] }); assert.equal(set.design, 'aura'); assert.equal(restarts, 1);
});
await t('Vibe Lite’s lowered upload quality is not saved, and not changed while it is on', async () => {
  useUploadQuality.getState().set('720p'); useVibeLite.setState({ on: true }); assert.equal((await B.gatherPrefs()).upload, null); await B.applyPrefs({ ...got, upload: 'original' }, scope()); assert.equal(useUploadQuality.getState().q, '720p');
  useVibeLite.setState({ on: false }); await B.applyPrefs({ ...got, upload: 'original' }, scope()); assert.equal(useUploadQuality.getState().q, 'original');
});
await t('during a call, with the switch off, or after the account changed: nothing is changed', async () => {
  useTabPrefs.getState().reset(); const s = scope(); const free = holdCall(); await assert.rejects(B.applyPrefs(got, s), /call/); free();
  sw(false); await assert.rejects(B.applyPrefs(got, s), /switched this off/); sw(true);
  await api.saveAccountToken({ id: 'B', handle: '@B', name: 'B', hue: 1 }, 'tokB'); await api.activateAccount('B'); await assert.rejects(B.applyPrefs(got, s), /changed account/);
  assert.deepEqual(useTabPrefs.getState().hidden, []); assert.equal(set, null); assert.equal(restarts, 0);
});
console.log(bad ? `${bad} bad` : 'all good'); process.exit(bad ? 1 : 0);
