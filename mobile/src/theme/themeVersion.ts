// Live theme change (owner, release blocker, 8 Dec): a design, font or accessibility change no longer restarts the app.
// It bumps this version; App.tsx keys the navigation root on it, so the JS process and the session stay and the tree
// re-renders with the new tokens. RTL is the one change that still needs a real reload (lib/rtl.ts).
import { create } from 'zustand';

export const useThemeVersion = create<{ v: number; bump: () => void }>(set => ({ v: 0, bump: () => set(s => ({ v: s.v + 1 })) }));

/** Bump the tree in place (native and web: no reload). */
export const remountTheme = (): void => { useThemeVersion.getState().bump(); };

/** The key the navigation root is drawn with: the language and the theme version. Pure. */
export const rootKey = (uiLang: string, v: number): string => `${uiLang}-${v}`;
