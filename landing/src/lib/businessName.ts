// R111a: the registered business name on the legal, contact and grievance pages comes from one admin setting (server
// legal_settings, GET /public/legal → {businessName}, default "VibeLoop"). The built pages say the default; once the API answers,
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
