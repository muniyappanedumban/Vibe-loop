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
export const ROLES: [string, string][] = [['admin', 'Admin'], ['manager', 'Manager'], ['campaign_manager', 'Campaign manager'], ['creative_editor', 'Creative editor'], ['analyst', 'Analyst'],
  ['lead_operator', 'Leads'], ['billing_manager', 'Billing'], ['member', 'Member'], ['viewer', 'Viewer'], ['read_only', 'Read only']];
export const mayChange = (mine: string, theirs: string) => theirs !== 'owner' && (mine === 'owner' || (mine === 'admin' && theirs !== 'admin'));
export const rolesFor = (mine: string) => ROLES.filter(([k]) => mine === 'owner' || k !== 'admin');
