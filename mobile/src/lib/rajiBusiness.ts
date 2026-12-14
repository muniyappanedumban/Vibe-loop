// RAJI for business: the pure part of the screen, for node tests.
export type Tool = { id: string; name: string; sub: string; open: string | null; params: Record<string, unknown> | null; access: 'free' | 'plan'; on: boolean; why: 'admin' | 'you' | 'plan' | 'limit' | null; left: number | null };
export type Hub = { label: string; plan: { name: string; priceMonth: number; offered: boolean; mine: boolean }; tools: Tool[] };

/** Why a tool cannot be used, in plain words. A tool that is on shows how many uses are left today, when they are counted. */
export function whyLine(t: Tool): string {
  if (t.on) return t.left === null ? t.sub : `${t.sub} · ${t.left} left today`;
  return { admin: 'Switched off by LoopVib', you: 'You switched this off', plan: 'In the business plan', limit: "Today's uses are finished. Come back tomorrow." }[t.why ?? 'admin'];
}
/** Paise to a rupee label without paise when they are zero: 19900 -> ₹199. */
export const rupees = (paise: number): string => '₹' + (paise % 100 === 0 ? String(paise / 100) : (paise / 100).toFixed(2));
/** The owner's lines as points: trimmed, empty ones dropped, eight at most, 160 letters each. */
export const pointsOf = (text: string): string[] => text.split('\n').map(x => x.trim()).filter(Boolean).slice(0, 8).map(x => x.slice(0, 160));
