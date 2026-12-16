// Ads Manager app (R176), the read screens: the existing advertiser routes, checked against backend/app and the website's calls
// (web/src/pages.tsx, extra.tsx) on 7 Dec. GET only: nothing here saves, charges or sends.
//   GET /app-config                                   the page switches (as the website)
//   (there is NO GET /business/campaigns/{cid}: only PUT and DELETE; a campaign's own data comes from the list or its report)
//   GET /business/campaigns/{cid}/results             what the goal achieved (goals.ts GoalResults)
//   GET /business/campaigns/{cid}/report              delivery by day, reach, refunds (api.ts Report)
//   GET /business/leads                               {leads, retentionDays}; viewing is audited on the server
//   GET /business/invoices/{iid}                      one invoice with its GST lines
import { moduleCall } from '../lib/api';
const call = moduleCall('ads');   // X-Module: ads on every Ads Manager call (adsManagerApp)
import type { Campaign } from './api';

export type CampaignFull = Campaign & { type?: string; pricing?: string; dailyCap?: number | null; placements?: string[]; ctr?: number | null };
export type GoalResults = { objective: string; label: string; measured: boolean; count: number | null; costPer: number | null; note: string | null; valuePaise?: number | null; returnOnSpend?: number | null };
export type Report = CampaignFull & { reach: number | null; reachNote: string; refunded: number; metricsNote: string;
  byDay: { day: string; impressions: number; clicks: number; spend: number }[] };
export type Lead = { id: string; campaignId: string; creativeId: string; fields: Record<string, string>; at: number; stage?: string };
export type InvoiceFull = { id: string; number: string; kind: string; month: string; fy: string; gross: number; taxable: number; cgst: number; sgst: number;
  igst: number; tax: number; taxInvoice: boolean; buyerGstin: string; placeOfSupply: string; dueAt: number | null; at: number;
  seller?: { legalName: string; gstin: string; stateCode: string; address: string }; buyer?: { name: string; address: string; gstin: string }; sac?: string;
  lines?: { description: string; taxable: number; rateBps: number }[] };

const id = (x: string) => encodeURIComponent(x);
export const loadFeatures = () => call<{ features?: Record<string, unknown> }>('GET', '/app-config').then(r => r.features ?? {});
export const loadResults = (cid: string) => call<GoalResults>('GET', `/business/campaigns/${id(cid)}/results`);
export const loadReport = (cid: string) => call<Report>('GET', `/business/campaigns/${id(cid)}/report`);
export const loadLeads = () => call<{ leads: Lead[]; retentionDays: number }>('GET', '/business/leads');
export const loadInvoice = (iid: string) => call<InvoiceFull>('GET', `/business/invoices/${id(iid)}`);

// ---- batch B (rows 10, 17, 27, 32, 33), checked on the backend decorators, 7 Dec ----
//   GET /business/creatives?limit=50&before=            {items, next}  (campaign_wizard.library)
//   GET /business/billing                               the wallet, spendable, month limit (routes_ad_billing.billing_json)
//   GET /ads/library?q=&before=                         running ads (404 unless adworks.adLibrary is on for this person)
//   GET /learn/guides?module=glow&section=ads-learn     guides of a section; /learn/guides/{slug}?module=glow one guide
//   GET /business/campaigns/{cid}/suggestions           {enabled, items} (enabled false while adworks.ai is off)
export type CreativeRow = { id: string; title?: string; headline?: string; kind?: string; format?: string; status: string; at: number };
export type Billing = { wallet: number; spendable: number; setAside?: number; freeForNew?: number; spentThisMonth?: number; spendLimitMonth?: number | null; limitLeft?: number | null;
  creditLimit?: number; gstOn: boolean; gstin?: string };
export type LibraryAd = { campaignId: string; sponsor: string; verified: boolean; running: boolean; startAt: number; endAt: number;
  impressionsRange?: string | null; spendRange?: string | null; creatives: { headline?: string; title?: string; body?: string }[] };
export type Guide = { slug: string; title: string; summary?: string | null; minutes?: number; body?: string; updatedAt?: number };
export type Suggestion = { kind: string; title: string; explain: string };

const q = (v: string) => encodeURIComponent(v);
export const loadCreatives = (before?: string | null) => call<{ items: CreativeRow[]; next: string | null }>('GET', `/business/creatives?limit=50${before ? `&before=${q(before)}` : ''}`);
export const loadBilling = () => call<Billing>('GET', '/business/billing');
export const loadAdLibrary = (find: string, before?: string | null) => call<{ ads: LibraryAd[]; next: string | null; note?: string }>('GET', `/ads/library?q=${q(find)}${before ? `&before=${q(before)}` : ''}`);
export const loadGuides = (section: 'ads-learn' | 'ads-guide') => call<{ items: Guide[] }>('GET', `/learn/guides?module=glow&section=${section}`);
export const loadGuide = (slug: string) => call<Guide>('GET', `/learn/guides/${id(slug)}?module=glow`);
export const loadSuggestions = (cid: string) => call<{ enabled: boolean; items: Suggestion[] }>('GET', `/business/campaigns/${id(cid)}/suggestions`);

// ---- act rows (bg vibeloop4): only routes the server has ----
//   POST  /business/campaigns/{cid}/archive     (finished, cancelled or rejected only; 409 otherwise)
//   POST  /business/campaigns/{cid}/unarchive   (archived only)
//   POST  /business/campaigns/{cid}/{action}    pause | resume | cancel (routes_advertisers.business_action; 409 when the status doesn't allow it,
//                                               402/403 when resuming isn't allowed by the money checks)
//   PATCH /business/leads/{lid} {stage}         (owner only; 403 / 404 / 422)
//   GET   /org                                  {myRole} when team workspaces are on; 404/405 = single-owner account
export const archiveCampaign = (cid: string) => call<Campaign>('POST', `/business/campaigns/${id(cid)}/archive`, {});
export const unarchiveCampaign = (cid: string) => call<Campaign>('POST', `/business/campaigns/${id(cid)}/unarchive`, {});
export const campaignAction = (cid: string, action: 'pause' | 'resume' | 'cancel') => call<Campaign>('POST', `/business/campaigns/${id(cid)}/${action}`, {});
export const setLeadStage = (lid: string, stage: string) => call<{ id: string; stage: string }>('PATCH', `/business/leads/${id(lid)}`, { stage });
export const loadOrg = () => call<{ myRole?: string }>('GET', '/org').catch((e: unknown) => {
  const st = (e as { status?: number })?.status; if (st === 404 || st === 405) return 'none' as const; throw e;
});

// ---- row 35, notifications (bg vibeloop3's refs/keep/vl3-adsapp-notices a09cece27; biz_access campaigns.read) ----
//   GET  /business/notifications?before=&limit=   {items: [{id, kind, title, body, at, read, route}], nextBefore}
//   POST /business/notifications/{id}/read         {ok, id}  (marks the business's notice read for everybody in it)
export type BizNotice = { id: string; kind: string; title: string; body: string; at: number; read: boolean; route: string | null };
//   paging by (at, id) since vl3-adsapp-notices 21b4b48d5: send both before and beforeId, so notices sharing a millisecond aren't skipped
export type NoticeCursor = { before: number; beforeId: string | null };
export const loadNotices = (cur?: NoticeCursor | null) => call<{ items: BizNotice[]; nextBefore: number | null; nextBeforeId?: string | null }>('GET',
  `/business/notifications?limit=30${cur ? `&before=${cur.before}${cur.beforeId ? `&beforeId=${id(cur.beforeId)}` : ''}` : ''}`);
export const markNoticeRead = (nid: string) => call<{ ok: boolean; id: string }>('POST', `/business/notifications/${id(nid)}/read`, {});

// ---- R177 budget change (bg vibeloop3 800c5c8a3), behind adsBudgetChange; 202 = a second person must approve a large raise ----
export type BudgetResult = Campaign | { approvalRequired: true; request?: unknown };
export const changeBudget = (cid: string, budget: number, reason: string) => call<BudgetResult>('PUT', `/business/campaigns/${id(cid)}/budget`, { budget, reason });
