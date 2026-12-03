/** Where a list of full-screen pages stands after it changed: it keeps its place, or its last page when it got shorter. */
export const pageAt = (at: number, pages: number): number => Math.max(0, Math.min(at, pages - 1));
