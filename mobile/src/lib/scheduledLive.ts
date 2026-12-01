// ONE LIST 1016 scheduled live (server: routes_live_schedule, features.scheduledLive OFF by default). Same windows as the
// server, so the app refuses what the server would. Pure, tested.
export const MIN_AHEAD_MIN = 5; export const MAX_AHEAD_DAYS = 30; export const START_EARLY_MIN = 15;
export const validWhen = (at: number, now: number) => at >= now + MIN_AHEAD_MIN * 60_000 && at <= now + MAX_AHEAD_DAYS * 86_400_000;
export const canStart = (at: number, now: number) => now >= at - START_EARLY_MIN * 60_000;
/** "in 2h 5m" / "in 3 days" / "now" */
export const startsIn = (at: number, now: number) => { const m = Math.round((at - now) / 60000); if (m <= 0) return 'now'; if (m < 60) return `in ${m}m`; if (m < 1440) return `in ${Math.floor(m / 60)}h ${m % 60}m`; return `in ${Math.round(m / 1440)} days`; };
