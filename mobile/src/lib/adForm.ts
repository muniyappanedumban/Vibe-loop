// The short form of a lead-form ad. The same rules as the server (POST /ads/creatives/{id}/lead), so a person hears about a mistake before anything is sent.
export const AD_FIELDS = ['name', 'phone', 'email', 'city'] as const;
export type AdField = typeof AD_FIELDS[number];
export type AdForm = { id: string; fields: AdField[]; privacyUrl: string };
type Creative = { id?: string; format?: string; leadForm?: { fields?: string[]; privacyUrl?: string } | null } | null | undefined;

/** The form of this ad, or null: not a form ad, a field this app doesn't know, or no privacy page to show first. */
export function adForm(c: Creative): AdForm | null {
  const f = c?.leadForm?.fields ?? []; const url = c?.leadForm?.privacyUrl ?? '';
  if (!c?.id || c.format !== 'lead_form' || !f.length || !f.every(k => (AD_FIELDS as readonly string[]).includes(k)) || !/^https:\/\//i.test(url)) return null;
  return { id: c.id, fields: f as AdField[], privacyUrl: url };
}
/** The first field that can't be sent yet, or null. */
export function adFormGap(fields: AdField[], v: Partial<Record<AdField, string>>): AdField | null {
  return fields.find(k => { const x = (v[k] ?? '').trim(); return !x || (k === 'email' && !x.includes('@')) || (k === 'phone' && x.replace(/\D/g, '').length < 10); }) ?? null;
}
