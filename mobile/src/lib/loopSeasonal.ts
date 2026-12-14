// L1610 festival Loop templates (features.loopSeasonal, strict OFF): one more template while the admin's festival theme is live.
export const BASE_TEMPLATES = ['Comedy short', 'Educational', 'Series episode', 'Lifestyle', 'Podcast clip', 'Festival special', 'Cinema', 'Flicks'];
export function loopTemplates(features: unknown, campaign: { name?: string | null; endAt?: number } | null | undefined, now = Date.now()): string[] {
  const on = (features as Record<string, unknown>)?.loopSeasonal === true;
  const name = campaign?.name?.trim();
  if (!on || !name || (campaign?.endAt && campaign.endAt <= now)) return BASE_TEMPLATES;
  const t = `${name.slice(0, 40)} special`;
  return BASE_TEMPLATES.includes(t) ? BASE_TEMPLATES : [t, ...BASE_TEMPLATES];
}
