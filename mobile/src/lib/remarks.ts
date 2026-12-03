// R114 Remarks (owner 29 Nov "remarks given that also show for apps"; server vibeloop2 b08baeed9, admin vibeloop5): when a screen or
// feature is off or limited, the admin's short note is shown as PLAIN TEXT. /app-config carries remarks = { screens, features } only
// while features.remarks is ON. Never a link or markup; at most 280 characters; a missing key = no remark. Pure (test/remarks.test.ts).
export type Remarks = { screens?: Record<string, unknown>; features?: Record<string, unknown> } | null | undefined;
export const MAX_REMARK = 280;
/** The remark for a screen or a feature, or null. */
export function remarkFor(features: Record<string, unknown> | null | undefined, remarks: Remarks, where: { screen?: string; feature?: string }): string | null {
  if (features?.remarks !== true || !remarks || typeof remarks !== 'object') return null;
  const raw = where.screen ? remarks.screens?.[where.screen] : where.feature ? remarks.features?.[where.feature] : undefined;
  if (typeof raw !== 'string') return null;
  // plain text only: no control characters, no line breaks beyond one, trimmed and capped (counted in characters, so Indian scripts never split)
  const clean = raw.replace(/[\u0000-\u0008\u000B-\u001F\u007F]/g, '').replace(/\n{2,}/g, '\n').trim();
  return clean ? [...clean].slice(0, MAX_REMARK).join('') : null;
}
