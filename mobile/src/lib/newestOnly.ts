/** Several requests may be on their way; only the answer to the newest one counts, in whatever order they come back. */
export const newestOnly = () => { let n = 0; return { take: () => ++n, latest: (my: number) => my === n }; };
