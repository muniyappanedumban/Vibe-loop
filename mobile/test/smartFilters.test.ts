// R50 smart filters: safe styles only, words per language, tokens filled on the phone, switches respected.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { pickText, safeStyle, fillTokens, templateOn } from '../src/lib/smartFilters.ts';
test('words per language with fallbacks', () => { assert.equal(pickText({ en: 'Our town', ta: 'நம்ம ஊரு' }, 'ta'), 'நம்ம ஊரு'); assert.equal(pickText({ en: 'Our town' }, 'hi'), 'Our town'); assert.equal(pickText({ te: 'మన ఊరు' }, 'hi'), 'మన ఊరు'); });
test('only safe style values reach the screen', () => {
  const s = safeStyle({ font: 'https://evil/font.ttf', size: 999, color: 'red', gradient: ['#ffffff', 'url(x)'], animation: 'explode' as any, position: { x: 3, y: -1 } });
  assert.equal(s.font, 'NotoSans'); assert.equal(s.size, 200); assert.equal(s.color, '#FFFFFF'); assert.deepEqual(s.gradient, ['#ffffff']); assert.equal(s.animation, 'none'); assert.deepEqual(s.position, { x: 1, y: 0 });
});
test('tokens: India time, city only if chosen, weather empty, unknown removed', () => {
  const now = Date.UTC(2026, 11, 1, 18, 30);   // 2 Dec 00:00 IST
  assert.equal(fillTokens('{date}', { now }), '2 Dec 2026'); assert.match(fillTokens('{time}', { now, hours: 24 }), /^00:00$/);
  assert.equal(fillTokens('Hello {city} {weather} {lat}', { now, city: null }), 'Hello');
  assert.equal(fillTokens('நம்ம {city}', { now, city: 'Dharmapuri' }), 'நம்ம Dharmapuri');
});
test('switches: the collection switch shows a template; auto-fill only fills (vibeloop5)', async () => {
  const { autoFill } = await import('../src/lib/smartFilters.ts');
  const t = (type: any) => ({ id: 'x', type, name: 'x', text: { en: 'x' }, style: {} });
  assert.equal(templateOn(t('mood'), {}), false); assert.equal(templateOn(t('mood'), { smartFilters: true }), false); assert.equal(templateOn(t('mood'), { smartFilters: true, sfMood: true }), true);
  assert.equal(templateOn(t('time'), { smartFilters: true, sfTime: true }), true); assert.equal(templateOn(t('weather'), { smartFilters: true, sfWeather: true }), true);
  assert.deepEqual(autoFill({ sfAutoTime: true }), { time: true, place: false, weather: false });
  const now = Date.UTC(2026, 11, 1, 18, 30);
  assert.equal(fillTokens('{time} {city}', { now, auto: { time: false, place: false }, typed: { time: '7 pm', city: 'Salem' }, city: 'Dharmapuri' }), '7 pm Salem');
});
