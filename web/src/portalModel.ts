// The last parts of the owner's 18 advertiser portal screens: appeals (16), audience and monthly results (14), A/B tests (14), team roles (15). Each has its own
// switch, OFF unless the server says true. Pure; test/portal.test.ts.
type F = Record<string, unknown> | null | undefined;
export const PORTAL = { appeals: 'adworks.appeals', audience: 'adworks.audienceReport', abTests: 'adworks.abTests', teamRoles: 'adworks.teamRoles' } as const;
export const portalOn = (f: F, k: keyof typeof PORTAL) => f?.[PORTAL[k]] === true;

// ---------- appeals (GET /me/standing, POST /appeals) ----------
export type Appeal = { id: string; kind: string; target: string; status: string; note?: string | null; at: number };
export const latestAppeal = (all: Appeal[], kind: string, target: string) => all.filter(a => a.kind === kind && a.target === target).sort((a, b) => b.at - a.at)[0] ?? null;
export const appealText = (a: Appeal) => a.status === 'open' ? 'Your appeal is being checked.' : `Your last appeal was decided: ${a.status.replace(/_/g, ' ')}.${a.note ? ` ${a.note}` : ''}`;
export const appealReady = (reason: string) => reason.trim().length >= 10 && reason.trim().length <= 1000;

// ---------- policy centre (16): ads that were refused or need changes ----------
export const needsWork = <T extends { status: string }>(all: T[]) => all.filter(x => x.status === 'rejected' || x.status === 'changes');

// ---------- wallet history (11): why money moved, also when it belongs to a campaign ----------
const MOVED: Record<string, string> = { topup: 'Top-up', auto_topup: 'Automatic top-up', spend: 'Ad spend', refund: 'Refund', topup_back: 'Top-up returned', promo: 'Promo credit', adjust: 'Corrected by our team', bizapi: 'API messages' };
/** A gift of ad credit is written as a correction with "Gift to" or "Gift from" (ads_plus.py): it is no mistake that was put right. */
export const movedText = (e: { kind: string; note?: string | null }) => e.kind === 'adjust' && /^Gift (to|from) /.test(e.note ?? '') ? 'Gift of ad credit' : Object.hasOwn(MOVED, e.kind) ? MOVED[e.kind] : e.kind.replace(/_/g, ' ');
/** The text after the campaign's link. A charge's own note is an internal ID; a refund's says why. */
export const movedWhy = (e: { kind: string; campaignId?: string | null; note?: string | null }) => !e.campaignId ? e.note || '—' : e.kind === 'refund' && e.note ? `: ${e.note}` : '';

// ---------- events the server refused (11): never counted, never charged ----------
export type Invalid = { total: number | null; byReason: Record<string, number> };
const WHY: Record<string, string> = { token: 'No valid view', inactive: 'Campaign wasn’t running', session_cap: 'Shown too often in one visit', no_impression: 'Ad wasn’t seen first', no_view: 'Ad wasn’t watched first', duplicate: 'Counted already', daily_cap: 'Daily budget was used up' };
export const refusedRows = (v: Invalid | undefined): [string, number][] => Object.entries(v?.byReason ?? {}).sort((a, b) => b[1] - a[1]).map(([k, n]) => [Object.hasOwn(WHY, k) ? WHY[k] : 'Other', n]);

// ---------- audience (GET /business/campaigns/{id}/audience, /measurement) ----------
export type Reach = { reach: number | string; byAge: Record<string, number | string>; note: string };
export type Months = { conversionsByMonth: { month: string; people: number | string }[]; conversionsNote: string };
/** Known age groups only, youngest first. */
export const ageRows = (r: Reach) => Object.entries(r.byAge).filter(([k]) => k !== 'unknown').sort(([a], [b]) => a.localeCompare(b));

// ---------- A/B tests (GET/POST /business/experiments). Only clicks: the server gives no numbers for other results ----------
export type Arm = { campaignId: string; reach: number | null; conversions: number | null; rate: number };
export type Test = { id: string; name: string; metric: string; status: string; arms: Arm[]; leader: string | null; confidence: number | null; significant: boolean };
export const MIN_REACH = 50;      // fewer people say nothing about an ad, and too much about the people
const few = (a: Arm) => a.reach == null || a.reach < MIN_REACH;
export const armText = (a: Arm) => few(a) ? `Fewer than ${MIN_REACH} people so far` : `${a.reach!.toLocaleString('en-IN')} people, ${a.conversions == null ? 'clicks not shown' : `${(a.rate * 100).toFixed(1)}% clicked`}`;
export const verdict = (t: Test, name: (id: string) => string) => t.arms.some(few) ? 'Too early to say.'
  : t.significant && t.leader ? `${name(t.leader)} is doing better (${Math.floor((t.confidence ?? 0) * 100)}% sure).` : 'No clear winner yet.';
export const canStart = (name: string, ids: string[]) => name.trim().length >= 2 && ids.length >= 2 && ids.length <= 4;

// ---------- team (PUT/DELETE /org/members/{id}) ----------
// R175.1: the owner's role names on the existing permission keys (old keys keep working; nothing new is granted).
// The account owner is "Business Owner"; "Super Admin" is LoopVib staff and is never given here.
export const ROLES: [string, string][] = [['admin', 'Admin'], ['manager', 'Advertising Manager'], ['campaign_manager', 'Campaign Manager'], ['creative_editor', 'Creative Manager'], ['analyst', 'Analyst'],
  ['lead_operator', 'Leads'], ['billing_manager', 'Finance Manager'], ['marketing_manager', 'Marketing Manager'], ['customer_support', 'Customer Support'], ['member', 'Advertiser'], ['viewer', 'Viewer'], ['read_only', 'Read-only Staff']];
export const roleName = (k: string) => k === 'owner' ? 'Business Owner' : ROLES.find(r => r[0] === k)?.[1] ?? k;
export const mayChange = (mine: string, theirs: string) => theirs !== 'owner' && (mine === 'owner' || (mine === 'admin' && theirs !== 'admin'));
export const rolesFor = (mine: string) => ROLES.filter(([k]) => mine === 'owner' || k !== 'admin');
