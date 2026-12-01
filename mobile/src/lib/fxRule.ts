/** Fx changesOnly rule (pure): animate on a change after mount, never on mount. */
export const fxShouldRun = (changesOnly: boolean, mounted: boolean, prev: unknown, next: unknown) => (!changesOnly ? true : mounted && !Object.is(prev, next));
