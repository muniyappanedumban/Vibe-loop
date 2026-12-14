import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mayOpen, pageOn, shownPages } from '../src/ads/gates';
import { countOrDash, ctrText, dayTotals, leadLine, paragraphs, rateText, taxRows } from '../src/ads/readModel';

test('the website role rule: no `can` shows everything; leads needs leads.read; reports need reports.read', () => {
  assert.equal(mayOpen(undefined, '/leads'), true);
  assert.equal(mayOpen(['campaigns.read'], '/leads'), false);
  assert.equal(mayOpen(['leads.read'], '/leads'), true);
  assert.equal(mayOpen(['billing.read'], '/analytics'), false);
  assert.equal(mayOpen(['reports.read'], '/analytics'), true);
  assert.equal(mayOpen(['campaigns.read'], '/campaigns/abc/edit'), false);
});

test('a page with its own switch shows only while it is exactly true', () => {
  assert.equal(pageOn({}, 'learn'), false);
  assert.equal(pageOn({ 'adworks.learn': 'yes' }, 'learn'), false);
  assert.equal(pageOn({ 'adworks.learn': true }, 'learn'), true);
  assert.equal(pageOn(null, 'leads'), true);                        // no switch of its own
  assert.deepEqual(shownPages({}, ['billing.read']).map(p => p.page), ['billing', 'invoices']);
  assert.deepEqual(shownPages({ 'adworks.adLibrary': true, 'adworks.ai': true, 'adworks.learn': true }, []).map(p => p.page), ['ad-library', 'ai', 'learn']);   // no role needed, the switch decides
});

test('numbers held back stay held back; ctr and day totals', () => {
  assert.equal(countOrDash(null), '—');
  assert.equal(countOrDash(123456), '1,23,456');
  assert.equal(ctrText(null, 4), '—');
  assert.equal(ctrText(0, 0), '—');
  assert.equal(ctrText(2000, 37), '1.9%');
  assert.deepEqual(dayTotals([{ impressions: 10, clicks: 1, spend: 500 }, { impressions: 5, clicks: 0, spend: 250 }]), { impressions: 15, clicks: 1, spend: 750 });
});

test('a lead line keeps the person\'s own answers, three at most, and is cut at 80', () => {
  assert.equal(leadLine({ name: 'Asha', phone: '98xxxxxx01', city: 'Salem', note: 'x' }), 'name: Asha · phone: 98xxxxxx01 · city: Salem');
  assert.equal(leadLine({ a: '  ', b: 'ok' }), 'b: ok');
  assert.equal(leadLine({ q: 'y'.repeat(120) }).length, 80);
  assert.equal(leadLine(null), '');
});

test('GST: one state shows CGST and SGST, another state IGST; the rate from basis points', () => {
  assert.deepEqual(taxRows({ cgst: 90, sgst: 90, igst: 0 }).map(r => r.label), ['CGST', 'SGST']);
  assert.deepEqual(taxRows({ cgst: 0, sgst: 0, igst: 180 }), [{ label: 'IGST', amount: 180 }]);
  assert.equal(rateText(1800), '18%');
});


test('a Learn article is plain paragraphs and list items, never HTML', () => {
  assert.deepEqual(paragraphs('Hello\nthere\n\n- one\n- two\n\n<b>x</b>'), [{ kind: 'p', text: 'Hello there' }, { kind: 'li', text: 'one' }, { kind: 'li', text: 'two' }, { kind: 'p', text: '<b>x</b>' }]);
  assert.deepEqual(paragraphs(null), []);
});

import { STAGES, campaignActions, canSetStage, stageError, stageOf } from '../src/ads/actModel';

test('campaign actions follow the server\'s own rules, writers only', () => {
  assert.deepEqual(campaignActions('active', ['campaigns.write']), ['pause', 'cancel']);
  assert.deepEqual(campaignActions('approved', undefined), ['pause', 'cancel']);
  assert.deepEqual(campaignActions('paused', undefined), ['resume', 'cancel']);
  assert.deepEqual(campaignActions('pending', undefined), ['cancel']);
  assert.deepEqual(campaignActions('completed', undefined), ['archive']);
  assert.deepEqual(campaignActions('rejected', undefined), ['cancel', 'archive']);
  assert.deepEqual(campaignActions('archived', undefined), ['unarchive']);
  assert.deepEqual(campaignActions('draft', undefined), []);
  assert.deepEqual(campaignActions('active', ['campaigns.read']), []);
});

test('lead stages: the website\'s list, owner only, the server\'s refusals in words', () => {
  assert.deepEqual([...STAGES], ['new', 'contacted', 'won', 'lost']);
  assert.equal(stageOf({}), 'new');
  assert.equal(stageOf({ stage: 'won' }), 'won');
  assert.equal(stageOf({ stage: 'odd' }), 'new');
  assert.equal(canSetStage('none'), true);
  assert.equal(canSetStage({ myRole: 'owner' }), true);
  assert.equal(canSetStage({ myRole: 'editor' }), false);
  assert.equal(canSetStage(null), false);
  assert.match(stageError(403), /owner/);
});

test('notifications need campaigns.read in the app, as the server asks', () => {
  assert.equal(mayOpen(['billing.read'], '/notifications'), false);
  assert.equal(mayOpen(['campaigns.read'], '/notifications'), true);
  assert.equal(mayOpen(undefined, '/notifications'), true);
});

import { budgetOn, checkBudget, mayEditBudget } from '../src/ads/actModel';

test('budget change: strict switch, the server\'s states, writers only', () => {
  assert.equal(budgetOn({}), false);
  assert.equal(budgetOn({ adsBudgetChange: 'true' }), false);
  assert.equal(budgetOn({ adsBudgetChange: true }), true);
  assert.equal(mayEditBudget('active', ['campaigns.write']), true);
  assert.equal(mayEditBudget('paused', undefined), true);
  assert.equal(mayEditBudget('pending', undefined), false);
  assert.equal(mayEditBudget('active', ['campaigns.read']), false);
});

test('budget check before sending: range, spent, unchanged, raise owner only, reason', () => {
  const c = { budget: 500000, spent: 120000 };
  assert.deepEqual(checkBudget('6,000', 'more reach', c, true), { ok: true, paise: 600000, raise: true });
  assert.deepEqual(checkBudget('4000.50', 'trim it', c, false), { ok: true, paise: 400050, raise: false });
  assert.equal(checkBudget('6000', 'more reach', c, false).ok, false);           // a non-owner can't raise
  assert.equal(checkBudget('1000', 'too low', c, true).ok, false);               // below spent
  assert.equal(checkBudget('5000', 'same', c, true).ok, false);                  // unchanged
  assert.equal(checkBudget('0.5', 'tiny', { budget: 500, spent: 0 }, true).ok, false);
  assert.equal(checkBudget('20000000', 'huge', c, true).ok, false);
  assert.equal(checkBudget('abc', 'words', c, true).ok, false);
  assert.equal(checkBudget('4000', 'why', c, true).ok, false);                    // reason too short
});

import { readFileSync } from 'node:fs';
test('R180: the mounted map holds back the screens that overlap Business*, and every page is gated', () => {
  const src = readFileSync(new URL('../src/ads/adsScreens.tsx', import.meta.url), 'utf8');
  for (const held of ['CampaignDetail', 'LeadsView', 'BillingView', 'InvoicesView', 'InvoiceView']) assert.ok(!new RegExp(`\\b${held}\\b`).test(src), held);
  assert.equal((src.match(/wrap\('/g) || []).length, 6);
});
