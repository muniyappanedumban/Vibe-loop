/** The guided tour for staff new to the panel (R67 row 65). Each stop opens a real page and says what it is for. No screen code. */
export type Stop = { page: string; title: string; text: string };
export const TOUR: Stop[] = [
  { page: 'dashboard', title: 'Dashboard', text: 'Today\'s counts come from the server. The Main switches card at the top turns a whole part of VibeLoop on or off.' },
  { page: 'switchdesk', title: 'Switch desk', text: 'One feature at a time: turn it on or off, hold it, see its history and put an older setting back.' },
  { page: 'settingstools', title: 'Settings tools', text: 'See what one person gets and why. Save a change as a draft, check the list, then publish it with a reason.' },
  { page: 'zones', title: 'Zones', text: 'Places in India grouped into zones. Settings and prices can differ by zone.' },
  { page: 'users', title: 'People', text: 'Find an account, see its state, change its role or pause it. Each action is written to Change history.' },
  { page: 'supportdesk', title: 'Vibe Desk', text: 'Support tickets: who is assigned, when an answer is due, replies, departments and rules.' },
  { page: 'adsdesk', title: 'Ads desk', text: 'Advertisers and campaigns waiting for review, with approve and reject.' },
  { page: 'money', title: 'Money', text: 'Payments, fees and payouts. Money switches stay off until the owner turns them on.' },
  { page: 'audit', title: 'Change history', text: 'Every change made in this panel, who made it and when. Nothing here can be edited.' },
];
const KEY = 'vibeloop.admin.tour';
/** The stop to show: null when the tour is not running. */
export const clamp = (i: number | null, n = TOUR.length): number | null => i === null || !Number.isInteger(i) || i < 0 || i >= n ? null : i;
export const step = (i: number, by: 1 | -1, n = TOUR.length): number | null => clamp(i + by, n);
export const label = (i: number, n = TOUR.length) => `Stop ${i + 1} of ${n}`;
export const seen = (): boolean => { try { return localStorage.getItem(KEY) === 'done'; } catch { return true; } };
export const markSeen = (): void => { try { localStorage.setItem(KEY, 'done'); } catch { /* private mode: the tour is simply offered again */ } };
export const START = 'vl-tour-start';
