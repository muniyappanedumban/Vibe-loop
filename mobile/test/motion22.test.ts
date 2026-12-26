import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
// R124: the 22 catalogue keys vibeloop4 wired (vl4-motion22) stay referenced by app code.
const KEYS = ['glow.sponsored_label', 'glow.ad_card_cta', 'glow.ads_manager_kpis', 'glow.budget_slider', 'glow.campaign_live', 'glow.lead_arrives',
  'glow.wallet_top_up', 'glow.pay_with_upi', 'both.checkout_open', 'both.credits_balance', 'both.quote_expiry', 'both.appearance', 'both.interview_booked',
  'both.lead_to_group', 'both.excel_pdf_export_done', 'both.meeting_link', 'both.job_post_live', 'both.verified_company', 'both.r132_safety_block_done',
  'both.r132_safety_warn_banner', 'both.r132_settings_privacy_toggle', 'both.r132_settings_gaming_section_open'];
const walk = (d: string): string[] => readdirSync(d).flatMap(f => { const p = join(d, f); return statSync(p).isDirectory() ? walk(p) : p.endsWith('.tsx') || p.endsWith('.ts') ? [p] : []; });
test('each wired motion key is used in app code', () => {
  const src = walk(new URL('../src', import.meta.url).pathname).map(p => __RFS(p, 'utf8')).join('\n');
  const cat = JSON.parse(__RFS(new URL('../src/lib/motionCatalogue.json', import.meta.url), 'utf8')) as { key: string }[];
  for (const k of KEYS) { assert.ok(cat.some(x => x.key === k), `${k} is in the catalogue`); assert.ok(src.includes(`'${k}'`) || src.includes(`"${k}"`), `${k} is wired`); }
});
