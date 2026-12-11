// Background gates (R185 performance audit, vibeloop8): the chat retry and the outbox flush keep their 15 s and 10 s timers,
// but do nothing while the app is not active. The 'active' listeners that already run on resume are unchanged.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = (p: string) => readFileSync(new URL(`../src/${p}`, import.meta.url), 'utf8');

test('the chat retry timer does nothing while the app is in the background (cold start unknown counts as active)', () => {
  const t = src('chat/useChat.ts');
  assert.match(t, /setInterval\(\(\) => \{ if \(useOutbox\.getState\(\)\.online && AppState\.currentState !== 'background'\) retryIfStale\(\); \}, 15_000\)/);
  assert.match(t, /AppState\.addEventListener\('change', s => \{ if \(s === 'active'\) retryIfStale\(\); \}\);/, 'resume still retries');
});

test('the outbox flush timer does nothing while the app is in the background (cold start unknown counts as active)', () => {
  const t = src('lib/outbox.ts');
  assert.match(t, /setInterval\(\(\) => \{ if \(AppState\.currentState !== 'background' && useOutbox\.getState\(\)\.items\.length\) flush\(\); \}, 10_000\)/);
  assert.match(t, /AppState\.addEventListener\('change', s => \{ if \(s === 'active'\) flush\(\); \}\);/, 'resume still flushes');
});
