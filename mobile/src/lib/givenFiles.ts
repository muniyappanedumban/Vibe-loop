// A computer: photos and videos dropped on an open chat or pasted into it (webDragDrop, OFF). They wait here for the chat's own way of sending, so every question, lock and limit of the chat holds for them too.
export type Given = { uri: string; name: string; mime: string; size: number; kind: 'image' | 'video'; /** its size in dots, when it is known */ w?: number; h?: number; /** a drawn person on a clear ground: already cut out */ clear?: boolean };
let room: ((list: Given[]) => void) | null = null; let held: Given[] = [];
/** An open chat takes files from now on; the answer ends that. */
export const chatTakes = (f: (list: Given[]) => void) => { room = f; return () => { if (room === f) room = null; }; };
export const chatOpen = () => !!room;
export const giveChat = (list: Given[]) => { if (!room || !list.length) return false; room(list); return true; };
export const hold = (list: Given[]) => { held = list; };
/** once */
export const takeHeld = () => { const l = held; held = []; return l; };
