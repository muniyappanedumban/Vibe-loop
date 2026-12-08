// Draftbox client: autosave the composer to the server (PUT /me/drafts/{id}) so a draft follows you to another device.
// Saves are debounced; each save carries the version we last saw, so an edit made on another device is detected (409)
// and the newer copy is offered instead of silently overwritten. Off when features.drafts is off or the user is offline.
import { useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import { call, online } from './api';
import { useFeature } from './config';
import { uid } from './util';

export type DraftBody = Record<string, any>;
export type Draft = { id: string; kind: 'post' | 'thought' | 'story'; title: string; body: DraftBody; version: number; device: string; createdAt: number; updatedAt: number };
export const DEVICE = `${Platform.OS}`;

export const listDrafts = () => call<{ items: Draft[]; max: number }>('GET', '/me/drafts');
export const deleteDraft = (id: string) => call('DELETE', `/me/drafts/${id}`);

type State = 'idle' | 'saving' | 'saved' | 'conflict' | 'error' | 'off';
/**
 * Autosave `body` as draft `initialId` (or a new id once there is something worth saving).
 * `onConflict` receives the server's newer copy when another device changed it.
 */
export function useAutosave(kind: Draft['kind'], body: DraftBody, worthSaving: boolean, initialId?: string, onConflict?: (d: Draft) => void) {
  const on = useFeature('drafts');
  const [id, setId] = useState<string | undefined>(initialId); const [state, setState] = useState<State>(on ? 'idle' : 'off');
  const version = useRef<number | null>(null); const timer = useRef<any>(null); const first = useRef(true);
  const key = JSON.stringify(body);
  // the latest values, so saveNow (called from a button) saves what is on screen now
  const latest = useRef({ kind, body, worthSaving, id, onConflict }); latest.current = { kind, body, worthSaving, id, onConflict };
  // one id and one save at a time: a second save waits for the first (no duplicate draft, no false conflict with our own save)
  const idRef = useRef<string | undefined>(initialId); const flight = useRef<Promise<unknown> | null>(null);
  const push = async (): Promise<'saved' | 'conflict' | 'off' | 'error' | 'skipped'> => {
    while (flight.current) { await flight.current.catch(() => {}); }   // each save waits its turn (a loop: two waiters must not start together)
    const L = latest.current; if (!on || !online() || !L.worthSaving) return 'skipped';
    const did = idRef.current ?? uid('dr'); idRef.current = did; if (!id) setId(did);
    setState('saving');
    const run = (async (): Promise<'saved' | 'conflict' | 'off' | 'error'> => {
    try {
      const d = await call<Draft>('PUT', `/me/drafts/${did}`, { kind: L.kind, body: L.body, baseVersion: version.current ?? undefined, device: DEVICE });
      version.current = d.version; setState('saved'); return 'saved';
    } catch (e: any) {
      if (e?.status === 409 && e?.body?.current) { version.current = e.body.current.version; setState('conflict'); L.onConflict?.(e.body.current); return 'conflict'; }
      if (e?.status === 403) { setState('off'); return 'off'; }
      setState('error'); return 'error';
    }
    })();
    flight.current = run; try { return await run; } finally { if (flight.current === run) flight.current = null; }
  };
  useEffect(() => {
    if (first.current) { first.current = false; return; }  // don't save what we just loaded
    if (!on || !online() || !worthSaving) return;
    clearTimeout(timer.current);
    timer.current = setTimeout(() => { void push(); }, 1500);
    return () => clearTimeout(timer.current);
  }, [key, kind, worthSaving, on]);
  /** Save now (the header's Save draft): flushes the pending autosave at once and returns what happened. */
  const saveNow = async () => { clearTimeout(timer.current); return push(); };
  return { draftId: id, state, saveNow, setVersion: (v: number) => { version.current = v; }, discard: async () => { clearTimeout(timer.current); if (id) await deleteDraft(id).catch(() => {}); } };
}
