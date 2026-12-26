// Maths, step by step (features.mathSteps): every line must be worth the same as the line before it, and every answer must fit the problem.
import test from 'node:test';
import assert from 'node:assert/strict';
import { CLASS, right, solve, type Solved } from '../src/engines/mathsRules.ts';
import { seeded } from '../src/engines/core.ts';

const ok = (s: string, up?: number): Solved => { const r = solve(s, up); assert.ok(!('fault' in r), `${s} -> ${JSON.stringify(r)}`); return r as Solved; };
const fault = (s: string, up?: number) => { const r = solve(s, up); return 'fault' in r ? r.fault : `solved: ${r.answer}`; };
/** A line as a book writes it, worked out by the computer's own rules and not by ours. */
const worth = (line: string, x: Record<string, number> = {}): number => {
  let s = line.replace(/(\d+)\/(\d+)/g, '($1/$2)').replace(/−/g, '-').replace(/×/g, '*').replace(/÷/g, '/').replace(/²/g, '**2').replace(/³/g, '**3').replace(/\^/g, '**').replace(/\bof\b/g, '*').replace(/(\d+(?:\.\d+)?)%/g, '($1/100)').replace(/√(\d+(?:\.\d+)?|\([^()]*\))/g, 'Math.sqrt($1)');
  s = s.replace(/(\d|\))\s*(?=[a-z(])/g, (m, a) => `${a}*`).replace(/([a-z])\s*(?=[\d(a-z])/g, '$1*').replace(/M\*a\*t\*h\*\.s\*q\*r\*t\*\(/g, 'Math.sqrt('); s = s.replace(/[a-z]/g, (c, i) => (/Math\.sqrt/.test(s.slice(Math.max(0, i - 9), i + 9)) ? c : `(${x[c]})`));
  return Function(`return ${s.replace(/(^|[^\w)])-(\d+(?:\.\d+)?)\*\*/g, '$1-1*$2**')}`)();
};
const same = (a: number, b: number) => Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a), Math.abs(b));
/** All sides of all equations in a line are worth the same with this answer. */
const fits = (line: string, x: Record<string, number>) => line.split('\n').every(l => { const p = l.split('=').map(q => worth(q.trim(), x)); return p.length > 1 && p.every(v => same(v, p[0])); });

test('sums: brackets first, then of and powers, then times and divide, then plus and minus; a reason for every line', () => {
  const s = ok('2 + 3 x (8 - 3)^2 / 5'); assert.equal(s.answer, '17'); assert.deepEqual(s.steps.map(x => x.why.k), ['take', 'power', 'times', 'divide', 'plus']); assert.equal(s.steps[0].why.v?.first, '1'); assert.equal(s.steps[0].show, '2 + 3 × 5² ÷ 5'); assert.equal(s.steps[1].calc, '5 × 5 = 25');
  for (const [q, a] of [['12 ÷ 4 × 3', '9'], ['10-2-3', '5'], ['6 ÷ 1/2', '12'], ['12 ÷ 1/2 of 6', '4'], ['-3^2', '−9'], ['(-3)^2', '9'], ['15% of 240', '36'], ['0.5 + 0.25', '0.75'], ['1.2 × 3', '3.6'], ['√144 + 6', '18'], ['1,20,000 / 4', '30000'], ['7 ÷ 2', '7/2'], ['2^10', '1024'], ['5 - (-3)', '8'], ['3(4+1)', '15'], ['12/4/3', '1'], ['100 - 15% of 100', '85'], ['௧௨ + ௩', '15'], ['१२ × ३', '36'], ['2 + 2?', '4']] as const) assert.equal(ok(q).answer, a, q);
});
test('fractions: the same bottom number first, upside down for dividing, mixed numbers in and out', () => {
  const s = ok('1/2 + 1/3'); assert.equal(s.answer, '5/6'); assert.equal(s.steps[0].calc, '1/2 + 1/3 = 3/6 + 2/6 = 5/6'); assert.deepEqual(s.steps[0].why, { k: 'same_bottom', v: { n: '6' } });
  assert.equal(ok('3/4 ÷ 3/8').steps[0].calc, '3/4 ÷ 3/8 = 3/4 × 8/3 = 24/12 = 2'); assert.equal(ok('2 1/3 + 1 1/2').answer, '23/6'); assert.equal(ok('2 1/3 + 1 1/2').about, '= 3 5/6'); assert.equal(ok('1/6 + 1/3').steps[0].calc, '1/6 + 1/3 = 1/6 + 2/6 = 3/6 = 1/2'); assert.equal(ok('3/8 + 1/4').about, '= 0.625'); assert.equal(ok('1/3 × 2').about, '≈ 0.67');
});
test('four hundred sums: every line is worth the same as the problem', () => {
  const r = seeded(12), pick = <X,>(a: readonly X[]) => a[Math.floor(r() * a.length)]; let n = 0;
  const make = (d: number): string => { if (d === 0 || r() < 0.25) return r() < 0.15 ? `${1 + Math.floor(r() * 5)}/${2 + Math.floor(r() * 7)}` : String(1 + Math.floor(r() * 12)); const o = pick(['+', '-', '×', '÷'] as const), a = make(d - 1), b = make(d - 1), s = `${a} ${o} ${b}`; return r() < 0.45 ? `(${s})` : s; };
  for (let i = 0; i < 400; i++) { const q = make(3), s = solve(q); if ('fault' in s) { assert.ok(['unclear', 'big', 'zero'].includes(s.fault), `${q} ${s.fault}`); continue; } n++; const v = worth(s.ask); assert.ok(same(s.values[0].v, v), `${q}: ${s.answer} and not ${v}`); for (const x of s.steps) { assert.ok(same(worth(x.show), v), `${q}: ${x.show}`); if (x.calc) assert.ok(fits(x.calc, {}), x.calc); } assert.equal(s.steps[s.steps.length - 1].show, s.answer, q); }
  assert.ok(n > 300, String(n));
});
test('equations with one letter: every line fits the answer, and the answer is put in to check it', () => {
  const s = ok('3x + 5 = 20'); assert.equal(s.answer, 'x = 5'); assert.deepEqual(s.steps.map(x => x.show), ['3x = 15', 'x = 5']); assert.equal(s.steps[0].why.k, 'take_both'); assert.equal(s.check, '3 × 5 + 5 = 20');
  for (const [q, a] of [['2(x+3) = 4x - 8', 'x = 7'], ['x/2 + x/3 = 10', 'x = 12'], ['5 = 2y - 1', 'y = 3'], ['7 - x = 10', 'x = −3'], ['0.5x = 4', 'x = 8'], ['4x = 6', 'x = 3/2'], ['3(2a-1) = 2(a+5)+7', 'a = 5'], ['x+x+x = 21', 'x = 7'], ['x^2 + 3x = x^2 + 12', 'x = 4']] as const) assert.equal(ok(q).answer, a, q);
  assert.equal(ok('x + 1 = x + 2').end, 'none'); assert.equal(ok('2(x+1) = 2x + 2').end, 'any'); const r = seeded(4), c = () => Math.floor(r() * 19) - 9; let n = 0;
  for (let i = 0; i < 400; i++) { const [a, b, d, e, f] = [c(), c(), c(), c(), 1 + Math.floor(r() * 5)], q = i % 3 === 0 ? `${a}x + ${b} = ${d}x + ${e}` : i % 3 === 1 ? `${a}(x - ${f}) + ${b} = ${d}x` : `x/${f} + ${a} = ${d}x - ${e}`, t = solve(q); if ('fault' in t || t.end !== 'one') continue; n++; const x = { x: t.values[0].v }; assert.ok(fits(t.ask, x), `${q}: ${t.answer}`); for (const l of t.steps) assert.ok(fits(l.show, x), `${q}: ${l.show} with ${t.answer}`); assert.ok(right(t, t.answer) && right(t, String(x.x)) && !right(t, String(x.x + 1)), q); } assert.ok(n > 250, String(n));
});
test('two equations: one letter goes, the other is found, and both equations fit', () => {
  const s = ok('x + y = 10, x - y = 2'); assert.equal(s.answer, 'x = 6,  y = 4'); assert.ok(right(s, 'x=6, y=4') && right(s, 'y = 4 and x = 6') && right(s, '6, 4') && !right(s, '4, 6')); assert.equal(ok('x + y = 3; 2x + 2y = 7').end, 'none'); assert.equal(ok('x + y = 3\n2x + 2y = 6').end, 'any'); assert.equal(ok('2x + 3y = 12 and y = 2').answer, 'x = 3,  y = 2');
  const r = seeded(9), c = () => Math.floor(r() * 15) - 7; let n = 0; for (let i = 0; i < 400; i++) { const [a, b, d, e] = [c(), c(), c(), c()], X = c(), Y = c(), q = `${a}x + ${b}y = ${a * X + b * Y}, ${d}x + ${e}y = ${d * X + e * Y}`, t = solve(q); if ('fault' in t || t.end !== 'one') continue; n++; assert.deepEqual(t.values.map(v => v.v || 0), [X || 0, Y || 0], q); for (const l of t.steps) assert.ok(fits(l.show, { x: X, y: Y }), `${q}: ${l.show}`); } assert.ok(n > 300, String(n));
});
test('squares: split into brackets when it goes, the formula when it does not, and no answer when there is none', () => {
  const s = ok('x² - 5x + 6 = 0'); assert.equal(s.answer, 'x = 2  or  x = 3'); assert.deepEqual(s.steps.map(x => x.why.k), ['split', 'brackets', 'one_is_zero']); assert.equal(s.steps[1].show, '(x − 2)(x − 3) = 0'); assert.ok(right(s, '2, 3') && right(s, 'x=3 or x=2') && !right(s, '3') && !right(s, '2,3,4'));
  assert.equal(ok('x^2 = 49').answer, 'x = 7  or  x = −7'); assert.equal(ok('3x^2 - 12x = 0').answer, 'x = 0  or  x = 4'); assert.equal(ok('x^2 + 4x + 4 = 0').answer, 'x = −2'); const f = ok('x^2 - 4x + 1 = 0'); assert.equal(f.answer, 'x = 2 ± √3'); assert.equal(f.about, '≈ 3.73  or  0.27'); assert.equal(ok('x^2 + x + 1 = 0').end, 'none'); assert.equal(ok('(x+1)(x-4) = 0').answer, 'x = −1  or  x = 4');
  const r = seeded(31), c = (m = 9) => Math.floor(r() * (2 * m + 1)) - m; let n = 0, split = 0; for (let i = 0; i < 500; i++) { const [p, q, a, b] = [c(), c(), 1 + Math.floor(r() * 4), 1 + Math.floor(r() * 3)], ask = i % 2 ? `${a * b}x^2 + ${a * q + b * p}x + ${p * q} = 0` : `${a}x^2 + ${p}x = ${q}`, t = solve(ask); if ('fault' in t || t.end !== 'one') continue; n++; if (t.steps.some(x => x.why.k === 'split')) split++; for (const v of t.values) assert.ok(Math.abs((worth(t.ask.split('=')[0], { x: v.v })) - worth(t.ask.split('=')[1], { x: v.v })) < 1e-4, `${ask}: ${t.answer}`); if (i % 2) assert.ok(!t.about, ask); for (const l of t.steps.filter(x => ['split', 'brackets', 'smaller', 'zero_right', 'open', 'collect'].includes(x.why.k))) for (const v of t.values) assert.ok(Math.abs(worth(l.show.split('=')[0], { x: v.v })) < 1e-4 || !/= 0$/.test(l.show), `${ask}: ${l.show}`); } assert.ok(n > 350 && split > 120, `${n} ${split}`);
});
test('LCM, HCF and prime factors, also asked in Tamil and Hindi', () => {
  assert.equal(ok('LCM of 12, 18').answer, 'LCM = 36'); assert.equal(ok('hcf 24 36 60').answer, 'HCF = 12'); assert.equal(ok('HCF of 8 and 9').answer, 'HCF = 1'); assert.equal(ok('prime factors of 84').answer, '84 = 2 × 2 × 3 × 7'); assert.equal(ok('மீ.சி.ம 4, 6').answer, 'LCM = 12'); assert.equal(ok('महत्तम 12, 20').answer, 'HCF = 4'); assert.ok(right(ok('LCM of 12, 18'), '36') && right(ok('LCM of 12, 18'), 'lcm = 36'));
});
test('what it can not do it says, in a plain way, and never guesses', () => {
  for (const [q, f] of [['', 'empty'], ['hello there', 'hard'], ['5 / 0', 'zero'], ['1/0', 'zero'], ['3 +', 'unclear'], ['(2 + 3', 'unclear'], ['x^3 = 8', 'hard'], ['999999999999 × 999999999999', 'big'], ['√2', 'hard'], ['5', 'unclear'], ['x + y = 3', 'hard'], ['1 = 1', 'unclear'], ['2 $ 3', 'unclear'], ['x = = 3', 'unclear'], ['2^99', 'hard'], ['1/x = 2', 'hard']] as const) assert.equal(fault(q), f, q);
  const r = seeded(2), bits = '0123456789xy+-*/^()=%. ,√×÷'; for (let i = 0; i < 3000; i++) { const q = Array.from({ length: 1 + Math.floor(r() * 14) }, () => bits[Math.floor(r() * bits.length)]).join(''); const s = solve(q); assert.ok('fault' in s || (s.steps.length <= 40 && !/NaN|undefined|Infinity/.test(JSON.stringify(s))), q); }
  const c = solve('x² - 5x + 6 = 0', 8); assert.deepEqual(c, { fault: 'class', from: CLASS.square }); assert.equal(ok('3x + 5 = 20', 8).answer, 'x = 5');
});
import { another } from '../src/engines/mathsRules.ts';
test('practising: another problem of the same kind, with an answer as easy to write', () => {
  const r = seeded(77); for (const q of ['3x + 5 = 20', '2 + 3 x (8 - 3)', '1/2 + 1/3', 'x² - 5x + 6 = 0', 'x + y = 10, x - y = 2', 'LCM of 12, 18', '15% of 240', '12 ÷ 4 × 3']) { const a = ok(q); for (let i = 0; i < 8; i++) { const b = another(q, r); assert.ok(b, q); assert.notEqual(b, a.ask); const s = ok(b!); assert.equal(s.kind, a.kind); if (a.values.every(v => Number.isInteger(v.v))) assert.ok(s.values.every(v => Number.isInteger(v.v)), b!); } } assert.equal(another('hello', r), null);
});
import { readFileSync } from 'node:fs';
test('every reason a step can give has words, and every place in the words is filled', () => {
  const src = readFileSync(new URL('../src/engines/mathsRules.ts', import.meta.url), 'utf8'), words = readFileSync(new URL('../src/engines/mathWords.ts', import.meta.url), 'utf8'), have = new Set([...words.matchAll(/^\s+|(\w+): \(\) => \$t/gm)].map(m => m[1]).filter(Boolean)); assert.ok(have.size > 45, String(have.size));
  const used = new Set([...src.matchAll(/why[:(][^;]*/g)].flatMap(m => [...m[0].split('v:')[0].matchAll(/'([a-z_]{2,})'/g)].map(x => x[1])).filter(x => !['of', 'lcm', 'one'].includes(x))); used.add('of'); for (const k of used) assert.ok(have.has(k), k);
  const seen = new Map<string, Set<string>>(), r = seeded(5); const probe = ['2 + 3 x (8 - 3)^2 / 5', '1/2+1/3', '3/4 ÷ 3/8', '√144', '5 - (-3)', '-3^2', '2^-1', '15% of 240', '2(x+3) = 4x - 8', 'x/2 + x/3 = 10', '5 = 2y - 1', '7 - x = 10', 'x² - 5x + 6 = 0', '2x² = 50', 'x² + 1 = 0', '3x² - 12x = 0', 'x² - 4x + 1 = 0', 'x + y = 10, x - y = 2', '2x + 3y = 12, 3x + 2y = 13', '3x + y = 7, x + 2y = 4', 'x+y=3,2x+2y=7', 'LCM of 12, 18', 'HCF of 8 and 9', 'HCF of 24 36'];
  for (const q of probe) { const s = solve(q); if ('fault' in s) continue; for (const x of s.steps) seen.set(x.why.k, new Set([...(seen.get(x.why.k) ?? []), ...Object.keys(x.why.v ?? {})])); } void r; for (const [k, v] of seen) { const w = new RegExp(`\\b${k}: \\(\\) => \\$t\\(K \\+ '${k}', '((?:[^'\\\\]|\\\\.)*)'`).exec(words)![1]; for (const m of w.matchAll(/\{(\w+)\}/g)) assert.ok(v.has(m[1]), `${k} needs {${m[1]}}`); }
});
