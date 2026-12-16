// R111a: the registered business name on the legal, contact and grievance pages comes from one admin setting (server
// legal_settings, GET /public/legal → {businessName}, default "LoopVib"). The built pages say the default; once the API answers,
// the setting's value is shown. No API configured, or it fails: the default stays. One request per page load.
import { useEffect, useState } from 'react';
import { config } from '../config';
import { COMPANY } from '../content/company';

let cached: string | null = null;
let pending: Promise<string> | null = null;

export function cleanName(v: unknown): string | null {
  if (typeof v !== 'string') return null;
  const s = v.replace(/\s+/g, ' ').trim();
  return s.length >= 2 && s.length <= 120 && !/[<>{}]/.test(s) ? s : null;
}

function load(): Promise<string> {
  if (!config.apiBaseUrl) return Promise.resolve(COMPANY.legalName);
  pending ??= fetch(`${config.apiBaseUrl}/public/legal`, { credentials: 'omit' })
    .then(r => (r.ok ? r.json() : null)).then(j => (cached = cleanName(j?.businessName) ?? COMPANY.legalName))
    .catch(() => COMPANY.legalName);
  return pending;
}

export function useBusinessName(): string {
  const [name, setName] = useState(cached ?? COMPANY.legalName);
  useEffect(() => { let live = true; load().then(n => { if (live) setName(n); }); return () => { live = false; }; }, []);
  return name;
}

// vl5tab: Admin > Company & legal details (GET /legal/company, public fields only). Until the owner fills a field, or when the
// API doesn't answer, the built-in text (COMPANY / GRIEVANCE) stays, so nothing goes blank.
export type PublicCompany = { supportEmail: string; officerName: string; officerEmail: string; postalAddress: string; ackHours: number; resolveDays: number; courtCity: string; refundText: string; refundUpdatedAt: number | null };
const FALLBACK: PublicCompany = { supportEmail: config.supportEmail || COMPANY.email, officerName: '', officerEmail: '', postalAddress: '', ackHours: 24, resolveDays: 15, courtCity: 'Dharmapuri, Tamil Nadu', refundText: '', refundUpdatedAt: null };
const okEmail = (v: unknown) => typeof v === 'string' && /^[^@\s<>]+@[^@\s<>]+\.[A-Za-z]{2,}$/.test(v.trim()) ? v.trim() : '';
const text = (v: unknown, n: number) => typeof v === 'string' && v.trim().length <= n && !/[<>{}]/.test(v) ? v.trim() : '';
const num = (v: unknown, d: number) => typeof v === 'number' && Number.isFinite(v) && v > 0 ? v : d;
let coCached: PublicCompany | null = null; let coPending: Promise<PublicCompany> | null = null;

function loadCompany(): Promise<PublicCompany> {
  if (!config.apiBaseUrl) return Promise.resolve(FALLBACK);
  coPending ??= fetch(`${config.apiBaseUrl}/legal/company`, { credentials: 'omit' }).then(r => (r.ok ? r.json() : null)).then(j => {
    const g = j?.grievanceOfficer ?? {};
    return (coCached = { supportEmail: okEmail(j?.supportEmail) || FALLBACK.supportEmail, officerName: text(g.name, 120), officerEmail: okEmail(g.email), postalAddress: text(g.postalAddress, 400),
      ackHours: num(j?.complaintAckHours, 24), resolveDays: num(j?.complaintResolveDays, 15), courtCity: text(j?.courtCity, 80) || FALLBACK.courtCity,
      refundText: typeof j?.refundPolicyText === 'string' ? j.refundPolicyText.slice(0, 20000).trim() : '', refundUpdatedAt: typeof j?.refundPolicyUpdatedAt === 'number' ? j.refundPolicyUpdatedAt : null });
  }).catch(() => FALLBACK);
  return coPending;
}

export function useCompany(): PublicCompany {
  const [c, setC] = useState(coCached ?? FALLBACK);
  useEffect(() => { let live = true; loadCompany().then(v => { if (live) setC(v); }); return () => { live = false; }; }, []);
  return c;
}
