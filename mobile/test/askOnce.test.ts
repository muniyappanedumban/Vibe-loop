import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fresh } from '../src/lib/askOnce';

const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('the same thing is asked once within its little while, then again', () => {
  const m = new Map<string, number>();
  assert.equal(fresh(m, 'a', 60_000, 1000), true);
  assert.equal(fresh(m, 'a', 60_000, 30_000), false);
  assert.equal(fresh(m, 'b', 60_000, 30_000), true, 'another key is another ask');
  assert.equal(fresh(m, 'a', 60_000, 61_001), true, 'after the while it is asked again');
});

test('a tab tapped again within a minute does not re-ask in-app messages, announcements or the Glow moods row', () => {
  assert.ok(read('../src/components/InAppHost.tsx').includes("if (!askAgain(`inapp:${active}:${module}:${route}`, 60_000)) return;"));
  assert.ok(read('../src/components/AnnouncementHost.tsx').includes("(route === 'Home' || route === 'Chats') && askAgain(`ann:home:${active}`, 60_000)) pull('home')"));
  assert.ok(read('../src/components/GlowMoods.tsx').includes("askAgain('glowMoods', 30_000)"));
});
