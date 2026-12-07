// The app's own question and notice (owner, 29 Nov and 3 Dec: never the phone's grey pop-up or the browser's). Shown by components/Dialog, mounted once in App.tsx.
// confirm() answers true or false; closing it any other way is "no". test/noSystemPopups.test.ts keeps the others out.
import { create } from 'zustand';

export type DialogButton = { text: string; kind?: 'primary' | 'secondary' | 'destructive'; value?: unknown };
export type DialogSpec = { title: string; message?: string; buttons: DialogButton[]; cancelValue?: unknown };
let n = 0;
export type Asked = DialogSpec & { id: number; resolve: (v: any) => void };
export const useDialog = create<{ queue: Asked[] }>(() => ({ queue: [] }));

export const showDialog = <T = unknown>(spec: DialogSpec): Promise<T> => new Promise(resolve => useDialog.setState(s => ({ queue: [...s.queue, { ...spec, id: ++n, resolve }] })));
export const confirm = (o: { title: string; message?: string; ok?: string; cancel?: string; destructive?: boolean }): Promise<boolean> => showDialog<boolean>({ title: o.title, message: o.message, cancelValue: false,
  buttons: [{ text: o.cancel ?? 'Cancel', kind: 'secondary', value: false }, { text: o.ok ?? 'OK', kind: o.destructive ? 'destructive' : 'primary', value: true }] });
export const notify = (title: string, message?: string): Promise<void> => showDialog({ title, message, buttons: [{ text: 'OK', kind: 'primary' }] });
/** Answers the question on the screen; the next one in line follows. A second tap on the same question never answers the next one. */
export function answer(q: Asked, v: unknown) {
  if (useDialog.getState().queue[0] !== q) return;
  useDialog.setState(s => ({ queue: s.queue.slice(1) })); q.resolve(v);
}
