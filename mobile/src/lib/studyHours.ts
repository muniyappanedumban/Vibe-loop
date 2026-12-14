/** The hours offered for the daily study reminder; one saved elsewhere stays in the list. Pure: test/studyCards.test.ts. */
export const HOURS = (saved: number | null): number[] => [...new Set([7, 12, 17, 19, 21, ...(saved == null ? [] : [saved])])].sort((a, b) => a - b);
export const hourLabel = (h: number): string => `${h % 12 || 12} ${h < 12 ? 'AM' : 'PM'}`;
