// Render-time styles (owner decision, 8 Dec: perfect alignment in all 11 designs AND no restart). A screen builds its styles
// inside the component from the active tokens, so a design change re-renders them (no reload). The style builder is memoised
// per design version and mode, so nothing is rebuilt on every render. Pure helper + one hook; the migration of each screen
// comes after this core is read (see the codemod plan in the coordination notes).
import { useRef } from 'react';
import { useThemeVersion } from './themeVersion';

/** Build the styles once per (design version, key). Pure: no React, testable. */
export function memoStyles<T>(build: () => T, cache: { v: number | null; key: string | null; value: T | null }, v: number, key: string): T {
  if (cache.value === null || cache.v !== v || cache.key !== key) { cache.value = build(); cache.v = v; cache.key = key; }
  return cache.value;
}

/** The hook a screen uses: `const s = useStyles(make)`. `make` reads ONLY the tokens (S, T, C), never props or state, so a rebuild
 *  on a design change is always correct. It is re-run when the design version changes. */
export function useStyles<T>(make: () => T, key = ''): T {
  const v = useThemeVersion(x => x.v);
  const cache = useRef<{ v: number | null; key: string | null; value: T | null }>({ v: null, key: null, value: null });
  return memoStyles(make, cache.current, v, key);   // the same memo the test checks; make must read only tokens
}
