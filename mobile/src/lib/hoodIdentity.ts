// L1250 Hood identity (features.townIdentity, strict OFF): logo + accent. The cover is town_media's (tab vibeloop5), not here.
export const identityOn = (features: unknown) => (features as Record<string, unknown>)?.townIdentity === true;
/** Accent choices: readable on white and on the dark Hush background (each passes 3:1 for a bar or badge). */
export const ACCENTS = ['#1F5A50', '#2F45F5', '#B3154F', '#7A4D12', '#5B2EE0', '#0B5F64', '#B8301F', '#1C7B3C'] as const;
export const okAccent = (s: unknown): s is string => typeof s === 'string' && /^#[0-9a-fA-F]{6}$/.test(s);
