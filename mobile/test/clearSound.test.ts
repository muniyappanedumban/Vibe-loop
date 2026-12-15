// Clear sound and picture (owner approved 13 Dec): the admin's limits hold, and with the switch off nothing differs from today.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PREFS, cleanPrefs, micAsk, cameraAsk, volumeNow, stepVolume, withMode, qualityFor, fromRji, nudge, flat, pictureSteps, watchTune, modeNow, type SoundCfg } from '../src/lib/clearSound.ts';

const range = { volumeMax: 200, headphonesMax: 150, volumeStep: 10, volumeStart: 100, pictureMax: 100, pictureStep: 25 };
const on: SoundCfg = { calls: true, modes: true, boost: true, edit: true, picture: true, rji: true, range };

test('switch off: the microphone and camera are asked for as today', () => {
  assert.equal(micAsk(null, PREFS, true), true); assert.equal(micAsk({ ...on, calls: false }, PREFS, false), true); assert.equal(cameraAsk(null, PREFS), null);
  assert.equal(volumeNow({ ...on, boost: false }, { ...PREFS, volume: 200 }, true), 100);
});
test('clean my voice: off, normal and strong', () => {
  assert.equal((micAsk(on, { ...PREFS, clean: 'off' }, true) as any).noiseSuppression, false);
  assert.equal((micAsk(on, PREFS, true) as any).voiceIsolation, undefined); assert.equal((micAsk(on, { ...PREFS, clean: 'strong' }, true) as any).voiceIsolation, true);
  assert.equal((micAsk(on, PREFS, false) as any).googNoiseSuppression, true);
});
test('volume never passes the admin limit, and is lower when not on loudspeaker', () => {
  const p = { ...PREFS, volume: 200 };
  assert.equal(volumeNow(on, p, true), 200); assert.equal(volumeNow(on, p, false), 150); assert.equal(stepVolume(on, p, false, 1), 150); assert.equal(stepVolume(on, p, false, -1), 140);
  assert.equal(volumeNow({ ...on, range: { ...range, volumeMax: 120 } }, p, false), 120);
});
test('travel sets the strongest clean-up; normal puts it back', () => {
  const t = withMode(PREFS, 'travel'); assert.equal(t.clean, 'strong'); assert.equal(volumeNow(on, t, true), 150); assert.deepEqual(withMode(t, 'normal'), PREFS);
});
test('saved rubbish becomes valid choices', () => { assert.deepEqual(cleanPrefs({ mode: 'x', volume: 999, rji: 'yes' }), { ...PREFS, volume: 200 }); assert.deepEqual(cleanPrefs(null), PREFS); });
test('picture picks from the sizes on offer', () => {
  assert.equal(qualityFor('clear', ['720p', '240p', '1080p']), '1080p'); assert.equal(qualityFor('save', ['720p', '240p']), '240p'); assert.equal(qualityFor('clear', []), 'auto'); assert.equal(qualityFor('auto', ['720p']), 'auto');
});
test('RAJI changes nothing the admin or the person did not allow', () => {
  const yes = { ...PREFS, rji: true };
  assert.equal(fromRji(on, PREFS, { mode: 'travel' }), null); assert.equal(fromRji({ ...on, rji: false }, yes, { mode: 'travel' }), null); assert.equal(fromRji({ ...on, modes: false }, yes, { mode: 'travel' }), null);
  assert.equal(fromRji(on, yes, { mode: 'travel' })!.mode, 'travel'); assert.equal(fromRji(on, { ...yes, volume: 150 }, { louder: true })!.volume, 150); assert.equal(fromRji(on, yes, { junk: 1 }), null);
});
test('equaliser stays within 8 dB and picture steps stop at the admin limit', () => {
  let e = flat(); for (let i = 0; i < 9; i++) e = nudge(e, 0, 1); assert.deepEqual(e, [8, 0, 0, 0, 0]); assert.deepEqual(pictureSteps(range), [0, 25, 50, 75, 100]);
});

const all: SoundCfg = { ...on, watch: true, headset: true, notes: true, compare: true, strong: true };
test('while watching: nothing changes with the switch off; the admin limit and the headset limit hold', () => {
  const p = { ...PREFS, tone: 'bass' as const, watchVolume: 200 };
  assert.deepEqual(watchTune(on, p, 'none'), { eq: [0, 0, 0, 0, 0], volume: 100 }); assert.deepEqual(watchTune(null, p, 'none'), { eq: [0, 0, 0, 0, 0], volume: 100 });
  assert.equal(watchTune(all, p, 'none').volume, 200); assert.equal(watchTune(all, p, 'bluetooth').volume, 150); assert.deepEqual(watchTune(all, PREFS, 'none'), { eq: [0, 0, 0, 0, 0], volume: 100 });
  assert.equal(watchTune(all, { ...PREFS, mode: 'travel' }, 'none').volume, 130);
});
test('a connected headset picks its mode, unless the person chose another or said no', () => {
  assert.equal(modeNow(all, PREFS, 'wired'), 'headphones'); assert.equal(modeNow(all, PREFS, 'none'), 'normal'); assert.equal(modeNow(all, { ...PREFS, auto: false }, 'wired'), 'normal');
  assert.equal(modeNow(all, { ...PREFS, mode: 'travel' }, 'wired'), 'travel'); assert.equal(modeNow(on, PREFS, 'wired'), 'normal');
});
test('own equaliser values are kept only when they are five whole numbers', () => {
  assert.deepEqual(cleanPrefs({ own: [99, 0, 0, 0, -99] }).own, [8, 0, 0, 0, -8]); assert.deepEqual(cleanPrefs({ own: [1, 2] }).own, [0, 0, 0, 0, 0]);
});

test('noise control lifts voices in a busy place, inside the admin\'s limits, and only with its switch', () => {
  const c: SoundCfg = { ...on, watch: true, place: true }, busy = { ...PREFS, place: 'busy' as const }, loud = { ...PREFS, place: 'loud' as const };
  assert.deepEqual(watchTune({ ...c, place: false }, busy, 'none'), { eq: [0, 0, 0, 0, 0], volume: 100 });
  assert.equal(watchTune(c, busy, 'none').volume, 130); assert.equal(watchTune(c, loud, 'none').volume, 160); assert.equal(watchTune(c, loud, 'bluetooth').volume, 150); assert.ok(watchTune(c, busy, 'none').eq[3] > 0);
  assert.equal(volumeNow(c, loud, true), 160); assert.equal(volumeNow(c, loud, false), 150); assert.equal(volumeNow(c, { ...loud, volume: 80 }, true), 80);
  assert.equal(cleanPrefs({ place: 'x' }).place, 'quiet'); assert.equal(cleanPrefs({ tone: 'theatre' }).tone, 'theatre');
});
test('Videos: hiding the volume bar is remembered', () => { assert.equal(PREFS.bar, true); assert.equal(cleanPrefs({ bar: false }).bar, false); assert.equal(cleanPrefs({}).bar, true); });

test('Android: without Strong, calls keep react-native-webrtc\'s own audio untouched', () => {
  const dir = 'modules/loopvib-sound/android/src/main/java/app/loopvib/sound/', mod = readFileSync(dir + 'LoopvibSoundModule.kt', 'utf8'), mic = readFileSync(dir + 'CallMic.kt', 'utf8');
  assert.equal((mod.match(/CallMic\.install\(/g) ?? []).length, 1); assert.match(mod, /if \(CallMic\.wanted\(context\)\) CallMic\.install\(context\)/);
  assert.match(mic, /getBoolean\("strong", false\)/); assert.equal((mic.match(/audioDeviceModule = /g) ?? []).length, 1); assert.match(mic, /onWebRtcAudioRecordStart\(\) \{ if \(strong\)/);
});
test('Strong is asked of the phone only when the admin allows it and the person chose it', () => {
  assert.match(readFileSync('src/lib/soundNative.ts', 'utf8'), /N\.setStrong\(!!c\?\.calls && !!c\.strong && p\.clean === 'strong'\)/);
});
