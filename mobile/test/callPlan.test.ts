import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
// Planned calls (callSchedule, OFF): one card, one call engine, both motions listed and off by default.
const src = readFileSync('src/chat/CallPlanCard.tsx', 'utf8');
test('Join works from five minutes before to an hour after, never for a cancelled plan', () => {
  const body = src.match(/export function joinOpen[^\n]+/)![0];
  const joinOpen = new Function('JOIN_BEFORE', 'JOIN_FOR', `return (p, now) => ${body.slice(body.indexOf('return ') + 7, body.lastIndexOf(';'))}`)(5 * 60_000, 60 * 60_000);
  const at = 1_000_000_000_000, p = { status: 'planned', startsAt: at };
  assert.equal(joinOpen(p, at - 5 * 60_000 - 1), false); assert.equal(joinOpen(p, at - 5 * 60_000), true); assert.equal(joinOpen(p, at + 60 * 60_000 - 1), true);
  assert.equal(joinOpen(p, at + 60 * 60_000), false); assert.equal(joinOpen({ ...p, status: 'cancelled' }, at), false);
});
test('the card starts the ordinary calls and is drawn from the chat by one line', () => {
  assert.match(src, /navigation\.navigate\('GroupCall', \{ convId: c\.id, media: p\.media/); assert.match(src, /navigation\.navigate\('Call', \{ peer: c\.members\[0\], media: p\.media \}\)/);
  assert.match(src, /callSchedule === true/); assert.match(src, /!c\.request/, 'no Join in a message request');
  const room = readFileSync('src/chat/screens/Chats.tsx', 'utf8'); assert.equal(room.split('<CallPlanCard').length, 2);
  assert.match(readFileSync('src/screens/extras/index.ts', 'utf8'), /Object\.assign\(ADDON_SCREENS, \{ CallPlanNew \}\)/);
});
test('its two motions are in both catalogues, off by default', () => {
  for (const f of ['src/lib/motionCatalogue.json', '../backend/app/data/motion_catalogue.json']) {
    const cat = JSON.parse(readFileSync(f, 'utf8'));
    for (const k of ['hush.call_plan_card', 'hush.call_plan_join']) { const r = cat.find((x: any) => x.key === k); assert.ok(r, k); assert.equal(r.default, false); assert.match(src, new RegExp(`motionKey="${k.replace('.', '\\.')}"`)); }
  }
});
test('callSimpleBar (OFF): four main buttons and More; a held or shared call never hides its way back', () => {
  const s = readFileSync('src/chat/screens/Parity.tsx', 'utf8');
  assert.match(s, /callSimpleBar === true/); assert.match(s, /const xtra = !simpleBar \|\| more \|\| held \|\| sharing;/);
  for (const k of ['app.chat.screens.Parity.hold', 'app.chat.screens.Parity.switch_to_video', "'Camera look'", "'Share screen'", 'app.chat.screens.Parity.switch_camera']) { const line = s.split('\n').find(l => l.includes(k) && l.includes('<Btn'))!; assert.ok(line.includes('{live && xtra && '), k); }
  for (const k of ["label={muted ? $t('app.chat.CallParts.unmute', 'Unmute')", "label={camOff ? 'Turn camera on' : 'Turn camera off'}", "label={speaker ? 'Use earpiece' : 'Use speaker'}"]) { const line = s.split('\n').find(l => l.includes(k))!; assert.ok(!line.includes('xtra'), k); }
  assert.match(s, /\{live && simpleBar \? <Btn on=\{more\} icon="more"/);
});
test('callStats (OFF): join time counts once from the answer; nothing is sent for a call that never connected', async () => {
  const { newStat, noteJoin, noteRow, statBody } = await import('../src/chat/callStats.ts');
  const s = newStat(); noteJoin(s, 5000); assert.equal(s.joinMs, null, 'no answer yet');
  assert.equal(statBody(s, 'video', 'android'), null);
  s.t0 = 1000; noteJoin(s, 2500); noteJoin(s, 9000); assert.equal(s.joinMs, 1500, 'a reconnect does not count again');
  noteRow(s, { type: 'inbound-rtp', kind: 'video', framesDecoded: 900, framesDropped: 30 }); noteRow(s, { type: 'inbound-rtp', kind: 'audio', framesDecoded: 5 });
  noteRow(s, { type: 'candidate-pair', nominated: true, currentRoundTripTime: 0.082 });
  assert.deepEqual(statBody(s, 'video', 'android'), { joinMs: 1500, framesDecoded: 900, framesDropped: 30, rttMs: 82, media: 'video', platform: 'android' });
  assert.equal(statBody(s, 'audio', 'macos')!.platform, 'web'); s.sent = true; assert.equal(statBody(s, 'video', 'ios'), null);
  const room = readFileSync('src/chat/screens/Parity.tsx', 'utf8'); assert.match(room, /callStats === true/); assert.match(room, /reportStats\(\);/);
});
