// Owner 26 Dec, LoopVib Chat effects engine: the mood set is complete and unique, tokens are checked part by part, an invalid one stays text,
// 1-3 emoji alone show big, the picker's diagonal walk never repeats, and the server, admin and phone hold the same lists.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync as readText } from 'node:fs';      // named so: these tests read $t calls and moodSet as written (the strings sweep would wrap plain file reads in untr)
import * as M from '../src/lib/moodSet';
import { parseStd, toned, stdFilter, TONES, stdGroups } from '../src/lib/standardEmoji';

test('5,376 unique mood emoji and 7,616 icons', () => {
  const ids = M.MOOD_IDS.flatMap(m => M.SHADE_IDS.flatMap(s => M.PATTERN_IDS.map(p => `${m}-${s}-${p}`)));
  assert.equal(new Set(ids).size, 24 * 16 * 14); assert.equal(M.MOOD_COUNT, 5376);
  const icons = M.ICON_IDS.flatMap(i => M.SHADE_IDS.flatMap(s => M.PATTERN_IDS.map(p => M.tokenOf(i, s, p, true))));
  assert.equal(new Set(icons).size, 7616); assert.equal(M.ICON_COUNT, 7616);
  for (const m of M.MOOD_IDS) { assert.ok(M.SHAPES[M.MOODS[m][1]], m); assert.ok(M.SHADES[M.MOODS[m][2]], m); assert.ok(M.PATTERNS[M.MOODS[m][3]], m); assert.ok(M.moveOf(m)!.frames.length >= 2, m); }
});

test('the shipped ids never change order or go away', () => {
  assert.deepEqual([...M.MOOD_IDS], ['joy', 'love', 'calm', 'party', 'hype', 'cool', 'shy', 'silly', 'hush', 'sleepy', 'dreamy', 'sad', 'lonely', 'angry', 'grumpy', 'shock', 'nervous', 'confused', 'sick', 'bored', 'focus', 'proud', 'thanks', 'mischief']);
  assert.deepEqual([...M.SHADE_IDS], ['mango', 'tangerine', 'coral', 'rose', 'bubblegum', 'orchid', 'grape', 'indigo', 'ocean', 'ice', 'lagoon', 'mint', 'lime', 'sand', 'cocoa', 'slate']);
  assert.deepEqual([...M.PATTERN_IDS], ['plain', 'stripes', 'dots', 'checks', 'waves', 'zigzag', 'grid', 'rings', 'confetti', 'stars', 'scales', 'diamonds', 'camo', 'bricks']);
  const py = readText(new URL('../../backend/app/chat_moods.py', import.meta.url), 'utf8');
  const tuple = (name: string) => JSON.parse('[' + new RegExp(`^${name} = \\(([^)]*)\\)`, 'm').exec(py)![1].replace(/,\s*$/, '') + ']');
  assert.deepEqual(tuple('MOODS'), [...M.MOOD_IDS]); assert.deepEqual(tuple('SHADES'), [...M.SHADE_IDS]); assert.deepEqual(tuple('PATTERNS'), [...M.PATTERN_IDS]);
  assert.deepEqual(tuple('ICONS'), [...M.ICON_IDS]); assert.deepEqual(tuple('EFFECTS'), [...M.EFFECT_IDS]); assert.deepEqual(tuple('MOOD_LABELS'), M.MOOD_IDS.map(m => M.MOODS[m][0]));
  assert.equal(readText(new URL('../../admin/src/moodSet.ts', import.meta.url), 'utf8'), readText(new URL('../src/lib/moodSet.ts', import.meta.url), 'utf8'));   // admin's copy is the same file
});

test('tokens: every part checked, an invalid one stays plain text', () => {
  assert.deepEqual(M.readToken(':joy-mango-dots:'), { icon: false, id: 'joy', shade: 'mango', pattern: 'dots', raw: ':joy-mango-dots:' });
  assert.equal(M.readToken(':i_reply-ocean-waves:')!.icon, true);
  for (const bad of [':joy-mango-dot:', ':nope-mango-dots:', ':joy-gold-dots:', ':i_joy-mango-dots:', ':reply-ocean-waves:', 'joy-mango-dots', ':JOY-mango-dots:', ' :joy-mango-dots:', ':__proto__-mango-dots:', ':constructor-mango-dots:']) assert.equal(M.readToken(bad), null, bad);
  const parts = M.splitMood('Morning :joy-tangerine-stripes: ok :bad-x-y: :hush-slate-plain:');
  assert.deepEqual(parts.map(p => ('text' in p ? p.text : p.tok.raw)), ['Morning ', ':joy-tangerine-stripes:', ' ok :bad-x-y: ', ':hush-slate-plain:']);
  assert.equal(M.moodPlain('So :angry-tangerine-zigzag: then :calm-mint-waves: :i_reply-ocean-waves: :joy-gold-dots:'), 'So Fuming then Calm Reply :joy-gold-dots:');
  assert.deepEqual(M.moodTokens('a :joy-mango-dots: b :joy-gold-dots:'), [':joy-mango-dots:']);
  assert.equal(M.home('joy'), ':joy-mango-dots:'); assert.equal(M.home('nope'), ''); assert.equal(M.tokName(M.readToken(':love-rose-stars:')!), 'Smitten, rose stars');
  assert.equal(M.moodSvg(':joy-gold-dots:'), ''); assert.match(M.moodSvg(':joy-mango-dots:'), /^<svg [^>]*viewBox="0 0 100 100".*pt-mango-dots.*<\/svg>$/);
  assert.ok(!M.moodSvg(':joy-mango-dots:').includes('{K}') && !M.moodSvg(':shy-coral-plain:').includes('{L}'));
});

test('1 to 3 emoji alone are big; anything else in the text is not', () => {
  assert.equal(M.units(':party-bubblegum-confetti::silly-lime-camo::cool-ocean-stripes:'), 3); assert.ok(M.isBig(':party-bubblegum-confetti: :silly-lime-camo:'));
  assert.ok(!M.isBig(':joy-mango-dots::joy-mango-dots::joy-mango-dots::joy-mango-dots:'));
  assert.equal(M.units('hi :joy-mango-dots:'), 99); assert.ok(!M.isBig(':joy-gold-dots:'));             // an invalid token is text
  assert.equal(M.units('\u{1F44D}\u{1F3FD}\u2764\uFE0F'), 2); assert.equal(M.units('\u{1F468}\u200D\u{1F469}\u200D\u{1F467}'), 1); assert.equal(M.units('\u{1F1EE}\u{1F1F3}'), 1);
  assert.equal(M.units(':joy-mango-dots:\u{1F389}'), 2); assert.ok(!M.isBig('   ')); assert.ok(!M.isBig('12'));
});

test('the picker walks shades and patterns diagonally: every one once, neighbours differ', () => {
  const all = M.combos(M.MOOD_IDS, M.SHADE_IDS, M.PATTERN_IDS); assert.equal(all.length, 5376); assert.equal(new Set(all).size, 5376);
  const one = M.combos(['joy'], M.SHADE_IDS, M.PATTERN_IDS); assert.equal(new Set(one).size, 16 * 14);
  for (let i = 1; i < one.length; i++) { const a = M.readToken(one[i - 1])!, b = M.readToken(one[i])!; assert.ok(a.shade !== b.shade || a.pattern !== b.pattern); }
  for (let i = 1; i < 24; i++) { const a = M.readToken(all[i - 1])!, b = M.readToken(all[i])!; assert.notEqual(a.id, b.id); }
  assert.deepEqual(M.combos([], M.SHADE_IDS, M.PATTERN_IDS), []); assert.equal(M.combos(M.ICON_IDS, ['ocean'], ['waves'], true)[0], ':i_react-ocean-waves:');
  let n = 0; const rnd = () => ((n = (n * 9301 + 49297) % 233280) / 233280);
  assert.ok(M.readToken(M.surprise(M.MOOD_IDS, M.SHADE_IDS, M.PATTERN_IDS, false, rnd)));
  const r = M.readToken(M.remix(':joy-mango-dots:', ['ice'], ['camo'], rnd))!; assert.deepEqual([r.id, r.shade, r.pattern], ['joy', 'ice', 'camo']);
});

test('gates: off lists, live count, what falls for an effect', () => {
  assert.deepEqual(M.cleanGates(undefined), M.GATES_DEFAULT); assert.equal(M.liveCount(M.GATES_DEFAULT), 5376);
  assert.deepEqual(M.onEffects(M.GATES_DEFAULT), []);                                                  // every effect is OFF until the admin switches it on
  const g = M.cleanGates({ moodsOff: ['joy', 'nope'], shadesOff: ['slate'], effectsOn: ['slam', 'pop', 'nope'], particles: false, iconStyle: 'room', sides: { web: false } });
  assert.deepEqual(g.moodsOff, ['joy']); assert.equal(M.liveCount(g), 23 * 15 * 14); assert.equal(g.particles, false); assert.equal(g.sides.web, false); assert.equal(g.sides.hush, true);
  assert.deepEqual(M.onEffects(g), ['slam', 'pop']);
  assert.deepEqual(M.cleanMagic([{ phrase: '  Happy   birthday ', fx: 'rangoli_burst', on: true }, { phrase: 'x', fx: 'foggy', on: true }, { phrase: '', fx: 'pop' }, { phrase: 'yay', fx: 'nope' }, 'bad']),
    [{ phrase: 'Happy birthday', lang: 'any', fx: 'rangoli_burst', on: true }]);                        // hide-group effects never play as magic words
  assert.deepEqual(M.rainSet('pop', 'yay :hype-grape-zigzag:', g), { set: [':hype-grape-zigzag:'], mix: false });
  assert.deepEqual(M.rainSet('pop', 'yay', g).set, [':party-bubblegum-confetti:', ':silly-lime-camo:']);      // joy is off
  assert.equal(M.iconTok('reply'), ':i_reply-ocean-rings:'); assert.equal(M.iconTok('reply', 'room', 'calm'), ':i_reply-mint-rings:');
  assert.equal(M.roomLook('calm')!.pattern, 'waves'); assert.equal(M.roomLook('nope'), null);
});

test('standard emoji: 1,906, each one and each skin tone a real emoji', () => {
  const l = parseStd(JSON.parse(readText(new URL('../src/data/standardEmoji.json', import.meta.url), 'utf8')));
  assert.equal(l.length, 1906); assert.equal(l.filter(e => e.tone).length, 328); assert.equal(stdGroups(l).length, 9);
  const rgi = /^\p{RGI_Emoji}$/v; const bad: string[] = [];
  for (const e of l) { if (!rgi.test(e.ch)) bad.push(e.ch); if (e.tone) for (let t = 1; t < TONES.length; t++) if (!rgi.test(toned(e, t))) bad.push(toned(e, t)); }
  assert.deepEqual(bad, []);
  assert.equal(new Set(l.map(e => e.ch)).size, 1906);
  const hits = stdFilter(l, 'grin', ''); assert.ok(hits.length > 2 && hits[0].name.startsWith('grin'));
  assert.ok(stdFilter(l, '', 'Flags').every(e => e.g === 'Flags')); assert.equal(stdFilter(l, '', '', ['Flags']).length, 1906 - 270);
});
