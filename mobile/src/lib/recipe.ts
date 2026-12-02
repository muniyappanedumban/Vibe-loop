// Filters part 1: a lens drawn weaker than full strength (features.lookRecipes, off by default). Nothing is baked: the phone draws it.
// Inside the app a weakened lens travels as one word, "warm@0.6", so every place that already passes a lens key draws it the same way.
// It is never sent to the server in that form: there it is {look, strength} next to the plain lens key older apps understand.
export type Recipe = { look: string; strength: number };
export const STRENGTHS = [0.2, 0.4, 0.6, 0.8, 1] as const;
const ok = (n: unknown): n is number => typeof n === 'number' && Number.isFinite(n) && n >= 0.2 && n <= 1;
export function parseLens(lens?: string | null): { key: string | null; strength: number } {
  const i = lens ? lens.lastIndexOf('@') : -1; if (!lens || i < 0) return { key: lens ?? null, strength: 1 };
  const n = Number(lens.slice(i + 1)); return { key: lens.slice(0, i), strength: lens.slice(i + 1).trim() && ok(n) ? n : 1 };
}
/** The lens to draw. Only for the lens the recipe was made for; anything unknown is the lens as before. */
export function lensWith(lens: string | null | undefined, r: unknown, on: boolean): string | null {
  const x = r as Recipe | null | undefined;
  return on && lens && lens !== 'none' && !lens.includes('@') && x && x.look === lens && ok(x.strength) && x.strength < 1 ? `${lens}@${x.strength}` : lens ?? null;
}
/** What Create sends next to the lens, or nothing. */
export const recipeOf = (lens: string, strength: number, on: boolean): { recipe?: Recipe } =>
  on && lens !== 'none' && ok(strength) && strength < 1 ? { recipe: { look: lens, strength: Math.round(strength * 100) / 100 } } : {};
