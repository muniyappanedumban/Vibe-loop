// Audience size for the campaign wizard (server: POST /business/campaigns/estimate, vibeloop5 277413ea3). Always a BAND, never an exact
// count: the server sends audience.bucket ("1,000–5,000" …). The gauge shows where that band sits on the server's own scale. Pure; tested.
export const BUCKETS = ['fewer than 1,000', '1,000–5,000', '5,000–10,000', '10,000–50,000', '50,000–100,000', '100,000–500,000', '500,000–1,000,000', '1,000,000–5,000,000', 'over 5,000,000'] as const;
export type Audience = { bucket: string; low: number | null; high: number | null };
/** The band's step on the scale (1…9), or null for a bucket this page doesn't know (then only the text is shown). */
export const bucketStep = (a: Audience | null | undefined): number | null => {
  const i = a ? (BUCKETS as readonly string[]).indexOf(a.bucket) : -1;
  return i < 0 ? null : i + 1;
};
/** What a person reads: the band itself, with "accounts match today". Never the lower edge alone (that reads as an exact count). */
export const audienceText = (a: Audience | null | undefined): string | null => {
  if (!a?.bucket) return null;
  return a.bucket.startsWith('fewer than') ? `Fewer than ${a.bucket.slice(11)} accounts match today: too few to show more.` : a.bucket.startsWith('over')
    ? `More than ${a.bucket.slice(5)} accounts match today.` : `${a.bucket} accounts match today.`;
};
