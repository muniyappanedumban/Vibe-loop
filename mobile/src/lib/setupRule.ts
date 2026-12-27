// The rules of the "Finish setting up" card, pure (test/setupLeft.test.ts).
export type SetupLeft = { id: string; need: boolean; pct: number | null };
export type Got = { done: boolean; step?: string | null; steps?: string[] };
/** CAT10K M054.A10: how far along (steps the server runs; the current step counts as not done yet). */
export const leftOf = (id: string, r: Got): SetupLeft => { const i = (r.steps ?? []).indexOf(r.step ?? ''); return { id, need: !r.done, pct: r.steps?.length && i >= 0 ? Math.round((100 * i) / r.steps.length) : null }; };
/** What the open page shows next: a card goes at once, but a new one waits until the page is opened again. */
export const shownNext = (shown: boolean, need: boolean, opened: boolean) => need && (shown || opened);
