// My Day recipes: plain helpers for the recipes screen (no React). The server sends only recipes a named person has checked.
export type Ingredient = { name: string; qty?: number | null; unit?: string | null };
export type RecipeCard = { slug: string; title: string; diet: string; region: string; minutes: number; goals: string[]; servings: number;
  checkedBy: { name: string; role: string }; energy: { low: number; high: number; source: string } | null };
export type Recipe = RecipeCard & { ingredients: Ingredient[]; steps: string[] };

/** "1.5 cup Raw rice", "Salt": never a made-up amount. */
export function ingredientLine(i: Ingredient): string {
  const q = typeof i.qty === 'number' && isFinite(i.qty) && i.qty > 0 ? String(Math.round(i.qty * 100) / 100) : '';
  return [q, q ? (i.unit ?? '').trim() : '', i.name.trim()].filter(Boolean).join(' ');
}
/** The list address with only the filters that are set. */
export function listPath(f: { diet?: string | null; region?: string | null; maxMinutes?: number | null }): string {
  const q = [f.diet ? `diet=${encodeURIComponent(f.diet)}` : '', f.region ? `region=${encodeURIComponent(f.region)}` : '', f.maxMinutes ? `maxMinutes=${f.maxMinutes}` : ''].filter(Boolean).join('&');
  return '/myday/recipes' + (q ? `?${q}` : '');
}
export const servingsIn = (n: number) => Math.max(1, Math.min(20, Math.round(n)));
/** One line for the shopping list of the meal plan. */
export const toBuy = (r: Recipe): string[] => r.ingredients.map(ingredientLine).filter(Boolean);
