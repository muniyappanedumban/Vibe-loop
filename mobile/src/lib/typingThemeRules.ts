// Colours for the Hush typing area (R150). The phone's own keyboard can't be restyled by an app. Readable pairs only.
export const TYPING = { plum: ['#3B1D5E', '#FFFFFF'], sea: ['#0B4F5C', '#FFFFFF'], rose: ['#8E1F45', '#FFFFFF'], leaf: ['#14532D', '#FFFFFF'], sun: ['#FFD54A', '#201A00'], sand: ['#F3E3C8', '#33240F'] } as const;
export type TypingKey = keyof typeof TYPING;
export const typingOf = (k: unknown) => (typeof k === 'string' && Object.prototype.hasOwnProperty.call(TYPING, k) ? { bar: TYPING[k as TypingKey][0], ink: TYPING[k as TypingKey][1] } : null);
