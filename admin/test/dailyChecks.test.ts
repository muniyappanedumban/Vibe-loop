import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const page = readFileSync(new URL('../src/pages/DailyChecks.tsx', import.meta.url), 'utf8');
const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
const server = (f: string) => readFileSync(new URL(`../../backend/app/${f}`, import.meta.url), 'utf8');

test('the three checks have a screen, and each calls a route the server has', () => {
  assert.match(app, /\['dailychecks', 'Daily checks'\]/); assert.match(app, /dailychecks: 'audit\.read'/); assert.match(app, /dailychecks: DailyChecksPage/);
  for (const [file, route] of [['finance_close.py', '/admin/money/close'], ['finance_close.py', '/admin/money/close/{day}/reopen'], ['audit_chain.py', '/admin/audit/chain'], ['audit_chain.py', '/admin/audit/chain/anchor'],
    ['ato.py', '/admin/security/account-locks'], ['ato.py', '/admin/security/account-locks/unlock']]) assert.ok(server(file).includes(`"${route}"`), route);
  for (const used of ['/admin/money/close', '/reopen', '/admin/audit/chain?full=true', '/admin/audit/chain/anchor', '/admin/security/account-locks?identifier=', '/admin/security/account-locks/unlock']) assert.ok(page.includes(used), used);
});

test('a switched-off part says so, and a broken history is never sealed over', () => {
  for (const [r, name] of [['list', 'Closing the day'], ['c', 'The history check'], ['l', 'Ending a pause by staff']]) assert.ok(page.includes(`<Off r={${r}} title="${name}"`), `${name} shows its own switch when it is off`);
  assert.match(page, /disabled=\{busy \|\| !!d\.broken \|\| !d\.notYetAnchored\}/);
  assert.doesNotMatch(page.replace(/^type .*$/gm, ''), /\b(anchor|hash|chain|KV|paise)\b[^'"`/]*</i);      // no machine word in a visible sentence
});
