import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
const page = readFileSync('src/pages/PushReport.tsx', 'utf8'), camp = readFileSync('src/pages/Campaigns.tsx', 'utf8'), work = readFileSync('src/pages/OpenWork.tsx', 'utf8'), app = readFileSync('src/App.tsx', 'utf8');
test('nothing with an answer yet is a dash, never 0%', () => { assert.match(page, /return n \? Math\.round/); assert.match(page, /share\(r\) == null \? '—'/); });
test('the report stands on Notifications, one for each campaign, and given-up messages can be sent again', () => {
  assert.equal(app.split('<PushReport />').length, 2); assert.match(camp, /open === c\.id \? <CampaignReport id=\{c\.id\} \/>/); assert.match(work, /dead-letters\?status=\$\{st\}/); assert.match(work, /Given up<\/option>/);
});
test('it says that arrived is not read', () => assert.match(page, /not that somebody read it/));
