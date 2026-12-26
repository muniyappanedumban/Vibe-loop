/** What one part of the live engines adds to the lists in lib/liveEngines.ts, by switch. */
export type LivePart = { wordsOnly: string[]; mayPhoto: string[]; album: Record<string, [number, number]>; typed: Record<string, { c: string; n: number; what: string }[]>; noCut: string[] };
