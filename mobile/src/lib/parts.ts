/** A long list cut in parts of equal size; every line once, in its order. */
export const PART = 40;
export function partsOf<T>(items: readonly T[], size = PART): T[][] { const out: T[][] = []; for (let i = 0; i < items.length; i += size) out.push(items.slice(i, i + size)); return out; }
