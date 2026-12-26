// The festival's accent on the admin's frame: only on its day, never on money or security, always readable, and each staff person can turn it off.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { contrast, dress, festOff, plainPage, setFestOff } from '../src/festivalDress';
import { SECTION_OF } from '../src/adminSections';
const t = { on: true, accent: '#8a5000', ink: '#ffffff', endAt: 100 }, src = (p: string) => readFileSync(new URL('../src/' + p, import.meta.url), 'utf8');
test('only on its own day, on ordinary pages, for who did not turn it off', () => {
  assert.equal(dress(t, 'dashboard', false, 50)?.['--fest'], '#8a5000'); assert.equal(dress(t, 'dashboard', false, 100), null); assert.equal(dress(t, 'dashboard', true, 50), null); assert.equal(dress({ on: false }, 'dashboard', false, 50), null); assert.equal(dress(null, 'dashboard', false, 50), null);
  for (const accent of ['red', '#fff;x', '#ffd700']) assert.equal(dress({ ...t, accent }, 'dashboard', false, 50), null, accent);
});
test('money, security, law and danger keep the usual colours', () => {
  for (const p of ['finance', 'money', 'payouts', 'refunds', 'myupi', 'paymethods', 'plans', 'taxdesk', 'audit', 'privacy', 'lawful', 'emergency', 'flags', 'costs', 'commission', 'childsafety', 'allkeys', 'roles', 'nobody-knows']) assert.ok(plainPage(p), p);
  for (const p of ['dashboard', 'festivals', 'users', 'chat', 'analytics', 'blog']) assert.ok(!plainPage(p), p); assert.ok(Object.keys(SECTION_OF).some(p => !plainPage(p)));
});
test('every festival colour can be read: white on it, it on the page, its ink on its light tone', () => {
  let n = 0; for (let h = 0; h < 360; h += 7) for (const l of [20, 28, 34, 40]) { const f = (k: number) => { const a = 0.8 * Math.min(l / 100, 1 - l / 100), q = (k + h / 30) % 12; return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(q - 3, 9 - q, 1)))).toString(16).padStart(2, '0'); };
    const v = dress({ on: true, accent: `#${f(0)}${f(8)}${f(4)}` }, 'dashboard', false); if (!v) continue; n++; assert.ok(contrast(v['--fest'], '#ffffff') >= 4.5 && contrast(v['--fest'], '#f3f4f8') >= 4.5 && contrast(v['--fest-ink'], v['--fest-soft']) >= 4.5, JSON.stringify(v)); }
  assert.ok(n > 60);
});
test('the choice is kept for each staff person', () => {
  const box = new Map<string, string>(); (globalThis as any).localStorage = { getItem: (k: string) => box.get(k) ?? null, setItem: (k: string, v: string) => box.set(k, v), removeItem: (k: string) => box.delete(k) }; (globalThis as any).dispatchEvent = () => true;
  setFestOff('a', true); assert.ok(festOff('a') && !festOff('b')); setFestOff('a', false); assert.ok(!festOff('a'));
  assert.match(src('App.tsx'), /dress\(fest, slug, useFestOff\(\)\)/); assert.match(src('index.css'), /not \(prefers-contrast: more\)[^}]*:root:not\(\[data-adminlook\]\) \.app\[data-fest\]/); assert.match(src('pages/FestivalToday.tsx'), /Keep the usual colours for me/);
});
