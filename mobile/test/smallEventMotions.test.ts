// Eight listed motions, each played by one real change, OFF by default and off under Reduce Motion.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { placeAllowed } from '../src/lib/motionAllow';
const at = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8');
const ROWS = Object.fromEntries(JSON.parse(at('../src/lib/motionCatalogue.json')).map((r: any) => [r.key, r]));
const PLAYS: [string, string, string][] = [
  ['screens/Saathi', 'both.thinking', 'when={busy} trigger={busy}'],
  ['screens/Saathi', 'both.answer_reveal', "when={l.from === 'saathi' && i > 0}"],
  ['screens/extras/B6', 'hush.rsvp', 'trigger={p.counts.yes}'],
  ['screens/Orbit', 'hush.stop_sharing', 'when={!mine?.active} trigger={!!mine?.active}'],
  ['chat/screens/GroupInfo', 'hush.group_slow_mode', 'trigger={g.slowModeSec}'],
  ['screens/extras/B14', 'hush.vote_results', 'when={p.closed} trigger={p.closed}'],
  ['chat/ChatSafety', 'both.r132_safety_report_sent', "when={sent === 'sent'} trigger={sent}"],
  ['chat/screens/HushSettings', 'both.storage_cleanup', 'trigger={cleared}'],
];
for (const [file, key, rule] of PLAYS) test(`${key} plays on its own event only`, () => {
  const s = at(`../src/${file}.tsx`); const tag = s.split(`<Ev motionKey="${key}"`);
  assert.equal(tag.length, 2, 'one place'); assert.ok(tag[1].slice(0, tag[1].indexOf('><')).includes(rule), rule);
  const on = { motion: { places: { [key]: true } } };
  assert.equal(placeAllowed(ROWS[key], {}, key, false), false); assert.equal(placeAllowed(ROWS[key], on, key, false), true); assert.equal(placeAllowed(ROWS[key], on, key, true), false);
});
