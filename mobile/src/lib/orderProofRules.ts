/** Packing photos of an order (test/orderProof.test.ts; server: backend/app/shop_proof.py). */
export type Stage = 'before' | 'packed' | 'pickup' | 'delivered';
export type Step = { stage: Stage; at: number; checks: string[]; photos: (string | null)[] };
export type Proof = { orderId: string; role: 'shop' | 'buyer'; status: string; steps: Step[]; answer: { right: boolean; text: string; at: number } | null; canAdd: Stage[]; checks: Record<string, string[]>; canAnswer: boolean };
/** What the shop does next: the first step that has no photos yet; "packed" again when the buyer said it is not right. */
export const nextStage = (p: Pick<Proof, 'steps' | 'answer' | 'canAdd'>): Stage | null => {
  if (p.answer?.right === false && p.canAdd.includes('packed')) return 'packed';
  return p.canAdd.find(s => !p.steps.some(x => x.stage === s)) ?? p.canAdd[p.canAdd.length - 1] ?? null;
};
/** In the chat: the newest photos of each step, in the order things happened. The buyer sees nothing before the shop has sent them. */
export const lastPhotos = (p: Pick<Proof, 'steps' | 'role'>): Step[] => {
  if (p.role === 'buyer' && !p.steps.some(s => s.stage === 'packed')) return [];
  return (['before', 'packed', 'pickup', 'delivered'] as Stage[]).map(k => [...p.steps].reverse().find(s => s.stage === k)).filter((s): s is Step => !!s);
};
