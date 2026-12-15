export type Now = { planId: string; planName: string; amount: number; display: string; days: number };
export const isNow = (x: any): x is Now => !!x && typeof x.planId === 'string' && Number.isInteger(x.amount) && x.amount > 0 && typeof x.display === 'string' && Number.isInteger(x.days) && x.days > 0;
export const nowWords = (q: Now): string => `Or start ${q.planName} today: ${q.display} covers the difference for the ${q.days === 1 ? 'last day' : `${q.days} days`} left. Your renewal date stays the same.`;
