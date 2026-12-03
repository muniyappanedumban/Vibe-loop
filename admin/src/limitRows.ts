/** Limits and fees as [name, text] rows. A limit can be a group of its own (limits.write has one number per action): each part gets a row. */
export const limitRows = (o: Record<string, unknown>): [string, string][] => Object.entries(o).flatMap(([k, v]): [string, string][] =>
  v && typeof v === 'object' && !Array.isArray(v) ? limitRows(v as Record<string, unknown>).map(([x, y]) => [`${k} · ${x}`, y])
    : [[k, k === 'platformFee' && typeof v === 'number' ? (v * 100).toFixed(1) + '%' : typeof v === 'object' ? JSON.stringify(v) : String(v)]]);
