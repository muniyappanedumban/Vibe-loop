// How much room a page leaves under its header for the bar that lies over every page while a live location is shared (chat/LiveLocation.tsx). 0: no bar, nothing changes.
import { create } from 'zustand';
export const useBarRoom = create<{ h: number }>(() => ({ h: 0 }));
export const setBarRoom = (h: number): void => { const n = Math.max(0, Math.round(h)); if (useBarRoom.getState().h !== n) useBarRoom.setState({ h: n }); };
