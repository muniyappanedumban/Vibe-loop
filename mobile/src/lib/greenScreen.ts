// Green screen (features.greenScreen, strict OFF): pure helpers, tested in test/greenScreen.test.ts.
export const greenScreenOn = (features: unknown) => (features as Record<string, unknown>)?.greenScreen === true;
export const KEYS = ['green', 'blue'] as const;
export const STRENGTHS = [2, 4, 6, 8, 10] as const;
