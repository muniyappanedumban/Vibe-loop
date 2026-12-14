// Ads Manager app: the existing advertiser endpoints (web/src/api.ts shapes, backend routes_advertisers.py and routes_ad_billing.py).
import { moduleCall } from '../lib/api';
import type { AdState } from '../lib/shopAd';
const call = moduleCall('ads');   // X-Module: ads on every Ads Manager call (adsManagerApp)

export type Advertiser = { id: string; businessName: string; status: string; wallet: number; can?: string[] };
export type Campaign = { id: string; name: string; objective: string; status: string; budget: number; spent: number; remaining: number;
  impressions: number | null; clicks: number | null; startAt: number; endAt: number; reviewNote: string | null; state?: AdState | null };
export type Invoice = { id: string; number: string; month: string; gross: number; tax: number; at: number };

export const loadAccount = () => call<Advertiser>('GET', '/business/account');
export const loadCampaigns = () => call<Campaign[]>('GET', '/business/campaigns');
export const loadInvoices = () => call<{ invoices: Invoice[] }>('GET', '/business/invoices').then(r => r.invoices ?? []);
