// Sealed on: what can't be sent is said before the camera, the gallery, the file list or the recorder opens, never after the work is done.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const src = (p: string) => readFileSync(fileURLToPath(new URL('../src/' + p, import.meta.url)), 'utf8');
test('the real chat store keeps its Sealed rules (test/real/seal.mjs ran in no unit test before)', { timeout: 120_000 }, () => { const r = spawnSync(process.execPath, ['--no-warnings', fileURLToPath(new URL('./real/seal.mjs', import.meta.url))], { encoding: 'utf8', timeout: 110_000 }); assert.equal(r.status, 0, (r.stdout.match(/^FAIL.*$/gm) ?? [r.stderr.slice(-600)]).join('\n')); assert.ok((r.stdout.match(/^PASS /gm) ?? []).length >= 20); });
test('every way to a photo, a file or a voice note asks first', () => { const c = src('chat/screens/Chats.tsx');
  for (const [name, ask] of [['sendSelfie = (to: string) => run(async () => {', 'shutNow(filesShut);'], ['sendRound = () => run(async () => {', 'shutNow(filesShut);'], ['pickFiles = () => { setAttach(false); run(async () => {', 'shutNow(filesShut);'], ['setAttach(false); run(async () => {', 'shutNow(mediaShut);'], ['const record = (tapped = false) => {', "if (!sealMedia && shutBefore(c, 'voice')) return show(sealedWhy, true);"]] as const) { const i = c.indexOf(name); assert.ok(i > 0, name); assert.equal(c.slice(i + name.length, i + name.length + ask.length + 1).trim(), ask, name); }
  const send = c.slice(c.indexOf('const sendMedia = '), c.indexOf('const sendMany = ')); assert.ok(send.indexOf('shutNow(mediaShut)') < send.indexOf('pickMany('));
  assert.match(c, /filesShut = !!shutBefore\(c, 'photo'\), mediaShut = !sealMedia && filesShut/);
  assert.match(c, /\(\) => \(!sealMedia && shutBefore\(c, 'voice'\) \? show\(sealedWhy, true\) : show\(\$t\('app\.chat\.screens\.Chats\.hold_to_record_a_voice_note'/, 'a short tap on the microphone must not say "hold to record" when holding only refuses'); });
test('the rows that could only refuse are not offered, and one rule decides', () => { const c = src('chat/screens/Chats.tsx'), g = src('chat/sealGate.ts'), u = src('chat/useChat.ts');
  assert.equal((c.match(/mediaOn && !onceNoMedia && !mediaShut/g) ?? []).length, 6); assert.match(c, /multiOn && !sealed && !filesShut \?/); assert.match(c, /\(k !== 'later' \|\| !laterShut\)/); assert.match(c, /secOn\('later'\) && !laterShut \?/); assert.match(c, /\{mediaShut \? null : <CChip icon="clip" label=\{`File \(up to/);
  assert.match(g, /const no = shutBefore\(c, kind\); if \(no\) throw new Error\(no\);/); assert.equal((g.match(/unsealedSendBlock\(/g) ?? []).length, 1); assert.match(u, /toMyself\(get\(\)\.convs\.find\(x => it\.path === `\/conv\/\$\{x\.id\}\/messages`\)\) \? null : OLD_PLAIN/); });
