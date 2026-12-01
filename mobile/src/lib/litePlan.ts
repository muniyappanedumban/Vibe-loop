// Vibe Lite's one rule, pure so it is tested (vibeloop5): what to do with the stored originals.
//  ON with originals already stored → 'keep' (never overwrite them with already-reduced values)
//  ON with nothing stored → 'save'; OFF with originals → 'restore'; OFF with nothing → 'none'
export type Stored = { on?: boolean; saved?: unknown } | null | undefined;
export const litePlan = (prev: Stored, wantOn: boolean): 'keep' | 'save' | 'restore' | 'none' => wantOn ? (prev?.saved ? 'keep' : 'save') : (prev?.saved ? 'restore' : 'none');
