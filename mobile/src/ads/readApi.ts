// Ads Manager app (R176), the read screens: the existing advertiser routes, checked against backend/app and the website's calls
// (web/src/pages.tsx, extra.tsx) on 7 Dec. GET only: nothing here saves, charges or sends.
//   GET /app-config                                   the page switches (as the website)
//   (there is NO GET /business/campaigns/{cid}: only PUT and DELETE; a campaign's own data comes from the list or its report)
//   GET /business/campaigns/{cid}/results             what the goal achieved (goals.ts GoalResults)
//   GET /business/campaigns/{cid}/report              delivery by day, reach, refunds (api.ts Report)
//   GET /business/leads                               {leads, retentionDays}; viewing is audited on the server
//   GET /business/invoices/{iid}                      one invoice with its GST lines
import { call } from '../lib/api';
import type { Campaign } from './api';

export type CampaignFull = Campaign & { type?: string; pricing?: string; dailyCap?: number | null; placements?: string[]; ctr?: number | null };
export type GoalResults = { objective: string; label: string; measured: boolean; count: number | null; costPer: number | null; note: string | null };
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
