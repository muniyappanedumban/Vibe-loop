/** GET /me/subscription/give: my offer to somebody, or somebody's to me (planTransfer, OFF). Anything else = nothing is shown. */
export type Give = { on: boolean; canGive: boolean; why: string | null; offered: { handle: string; until: number } | null; got: { id: string; from: string; planName: string; until: number; offerEnds: number } | null };
export const isGive = (x: any): x is Give => !!x && typeof x === 'object' && typeof x.on === 'boolean' && typeof x.canGive === 'boolean'
  && (x.offered == null || typeof x.offered.handle === 'string') && (x.got == null || (typeof x.got.id === 'string' && typeof x.got.from === 'string' && typeof x.got.until === 'number'));
