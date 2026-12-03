// Pure part of useMatch.ts (tested).
export type Match<S> = { game?: string; convId?: string | null; id: string; players: string[]; turn: string | null; version: number; status: string; state: S };
/** An answer that arrives late never puts an older position back. Pure. */
export const newer = <S,>(now: Match<S> | null, got: Match<S>) => (now && now.id === got.id && now.version > got.version ? now : got);
