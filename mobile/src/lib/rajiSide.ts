// RAJI beside the page on a computer (raji01 + rji + webDesk, all OFF). Plain logic; the panel is components/RajiSide.tsx. (test/rajiSide.test.ts)
import { create } from 'zustand';
export type Wide = 'side' | 'wide';
export const useRajiSide = create<{ open: boolean; size: Wide; toggle: () => void; close: () => void; resize: () => void }>(set => ({
  open: false, size: 'side', toggle: () => set(s => ({ open: !s.open })), close: () => set({ open: false }), resize: () => set(s => ({ size: s.size === 'side' ? 'wide' : 'side' })) }));
/** The page beside it keeps at least 560. */
export const sideWidth = (size: Wide, win: number): number => Math.min(size === 'wide' ? 640 : 380, Math.max(320, win - 560));
/** What the RAJI screens get as their navigation: Back closes the panel; anything they open goes to the page beside it. */
export function sideNav(ref: { isReady: () => boolean; navigate: (r: any, p?: any) => void }, close: () => void): any {
  const go = (r: any, p?: any) => { if (ref.isReady()) ref.navigate(r, p); };
  const nav: any = { navigate: go, push: go, replace: go, goBack: close, canGoBack: () => true, isFocused: () => true, addListener: () => () => {}, setOptions: () => {}, setParams: () => {}, getState: () => undefined, getParent: () => undefined, dispatch: () => {}, getId: () => undefined };
  return nav;
}

/** Where the small RAJI button stands, from its own corner (right, bottom). A person can push it away from what it covers; it stays there until the app is closed. */
export const useDotAt = create<{ dx: number; dy: number; held: boolean }>(() => ({ dx: 0, dy: 0, held: false }));
/** After a push: always whole on the page, and at the nearer side, never in the middle of the words. */
export function dotStop(dx: number, dy: number, right: number, bottom: number, w: number, h: number, floor = 24): { dx: number; dy: number } {
  const left = 12 + 48 + right - w, x = right - dx + 24 > w / 2 ? left : 0;
  return { dx: x, dy: Math.min(bottom - floor, Math.max(bottom + 48 + 60 - h, dy)) };
}

/** The round Hush button is on the page: RAJI's small button stands beside it, not on it. */
export const useBubbleUp = create<{ up: boolean }>(() => ({ up: false }));

/** How high the writing row of the open chat is, with its "+" tools and the phone's own bar: RAJI's button stands above it, never on the voice button or a tool. */
export const useRoomFoot = create<{ foot: number }>(() => ({ foot: 0 }));
/** Where the button stands, from the bottom. null: the open tools leave no room for it, so it waits until they are closed. */
export const dotBottom = (route: string, foot: number, beside: boolean, high: number): number | null =>
  route === 'ChatRoom' && foot > 0 ? (foot + 60 > high * 0.6 ? null : Math.max(96, foot + 12)) : beside ? 112 : 96;
