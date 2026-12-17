// R123 rules editor and R132 screens 16 and 38 (trust.py cfg / validate_rules). Lists mirror trust_models.py. Pure; test/trustRules.test.ts. The server checks again.
export type Level = 'needed' | 'optional' | 'off'; export type Sides = { glow?: Level; hush?: Level }; export type Rules = Record<string, Record<string, Sides>>;
export type Seal = { enabled: boolean; glow: boolean; hush: boolean; ads?: boolean; two?: boolean };
/** R132 screen 16: what may ask for a check (trust.py activityList). */
export type Activity = { id: string; name: string; needs: string[][] | null; blocked: boolean };
// Saved, but the server doesn't ask for them anywhere yet (vibeloop8, 3 Dec): no single route starts them.
export const NOT_ASKED_YET = ['profession', 'public_figure', 'charity', 'commercial_hoods'];
export const PURPOSES: [string, string][] = [['just_me', 'Just me'], ['content_maker', 'Makes content'], ['business', 'Business'], ['professional', 'Professional'], ['ads_manager', 'Uses Ads Manager']];
export const ITEMS: [string, string][] = [['pan', 'PAN'], ['aadhaar', 'Aadhaar (masked)'], ['passport', 'Passport'], ['driving_licence', 'Driving licence'], ['voter_id', 'Voter ID'], ['gstin', 'GST'], ['udyam', 'Udyam'], ['bank', 'Bank account'],
  ['business_reg', 'Business registration'], ['professional_licence', 'Professional licence'], ['charity_reg', 'Charity registration'], ['selfie', 'Selfie'], ['fssai', 'FSSAI licence or registration'], ['realmark', 'Realmark check'], ['maker', 'Maker check'],
  ['inner_circle', 'Inner Circle check'], ['trusted_business', 'Trusted Business check'], ['seva', 'Seva check'], ['pro', 'Pro check'], ['teaching_paper', 'Teaching paper'], ['payout', 'Payout check'], ['selling', 'Selling check'], ['job_post', 'Job post check'], ['regulated_ad', 'Regulated ad check']];
export const SEALS: [string, string, string][] = [['realmark', 'Realmark', 'Individual'], ['maker', 'Maker', 'Creator'], ['inner_circle', 'Inner Circle', 'Exclusive creator'], ['trusted_business', 'Trusted Business', 'Business'], ['seva', 'Seva', 'Charity'], ['pro', 'Pro', 'Professional'], ['teacher', 'Checked by us', 'Teacher']];
const NEVER_NEEDED = ['gstin', 'udyam'];
/** Just me never needs anything; GST and Udyam are never needed. A paid check is refused by the server. */
export const levels = (purpose: string, item: string): Level[] => (purpose === 'just_me' || NEVER_NEEDED.includes(item) ? ['off', 'optional'] : ['off', 'optional', 'needed']);
/** One cell changes; everything else stays (the server replaces the whole rules object). */
export const withRule = (now: Rules, purpose: string, item: string, side: 'glow' | 'hush', level: Level): Rules =>
  ({ ...now, [purpose]: { ...(now[purpose] ?? {}), [item]: { ...(now[purpose]?.[item] ?? {}), [side]: level } } });
const label = (id: string): string => ITEMS.find(([k]) => k === id)?.[1] ?? (id.charAt(0).toUpperCase() + id.slice(1)).replaceAll('_', ' ');
/** Every group is needed; any one item of a group is enough. */
export const needsText = (needs: string[][] | null): string => (needs ?? []).filter(g => g.length).map(g => g.map(label).join(' or ')).join(', and ') || 'Nothing';
