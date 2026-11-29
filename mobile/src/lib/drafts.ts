// Draftbox client: autosave the composer to the server (PUT /me/drafts/{id}) so a draft follows you to another device.
// Saves are debounced; each save carries the version we last saw, so an edit made on another device is detected (409)
// and the newer copy is offered instead of silently overwritten. Off when features.drafts is off or the user is offline.
import { useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import { call, online } from './api';
import { same, scope } from './accountScope';
import { discard, enqueue } from './outbox';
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
  const on = useFeature('drafts'); const mine = useRef(scope()).current;   // the account that opened the composer: a draft is never saved as another's
  const [id, setId] = useState<string | undefined>(initialId); const [state, setState] = useState<State>(on ? 'idle' : 'off');
  const version = useRef<number | null>(null); const timer = useRef<any>(null); const first = useRef(true);
  const key = JSON.stringify(body); const idRef = useRef(initialId ?? uid('dr')); const unsaved = useRef(false); const done = useRef(false); const kept = useRef<string | null>(null); const flying = useRef(false); const latest = useRef({ key, kind, body, worthSaving }); latest.current = { key, kind, body, worthSaving };
  /** The words, queued as a draft for the account that wrote them: nothing it wrote is lost because the composer was closed. */
  const keep = (always = false) => { const l = latest.current; if (!(on || always) || done.current || !mine.account || !l.worthSaving) return false; unsaved.current = false; clearTimeout(timer.current);
    const did = flying.current ? uid('dr') : idRef.current;   // a save that is on its way may or may not have arrived: its own draft then, never a conflict with itself
    kept.current = 'draft_' + did; return enqueue({ id: 'draft_' + did, kind: 'draft', method: 'PUT', path: `/me/drafts/${did}`, body: { kind: l.kind, body: l.body, baseVersion: flying.current ? undefined : version.current ?? undefined, device: DEVICE }, label: `Draft · ${String(l.body.text ?? '').slice(0, 30)}` }, mine.account); };
  useEffect(() => {
    if (first.current) { first.current = false; return; }  // don't save what we just loaded
    if (!on || !online() || !worthSaving || !same(mine)) return;
    clearTimeout(timer.current); unsaved.current = true; done.current = false;
    timer.current = setTimeout(async () => {
      if (!same(mine)) return;
      const did = idRef.current; if (!id) setId(did);
      setState('saving'); flying.current = true;
      try {
        const d = await call<Draft>('PUT', `/me/drafts/${did}`, { kind, body, baseVersion: version.current ?? undefined, device: DEVICE });
        version.current = d.version; if (latest.current.key === key) unsaved.current = false; setState('saved');
      } catch (e: any) {
        if (e?.status === 409 && e?.body?.current) { version.current = e.body.current.version; setState('conflict'); onConflict?.(e.body.current); }
        else if (e?.status === 403) setState('off');
        else setState('error');
      } finally { flying.current = false; }
    }, 1500);
    return () => clearTimeout(timer.current);
  }, [key, kind, worthSaving, on]);
  useEffect(() => () => { if (unsaved.current) keep(); }, []);   // closed (by a change of account too) before the words were saved
  return { keep, isSent: () => done.current, sent: () => { unsaved.current = false; done.current = true; if (kept.current) discard(kept.current); }, draftId: id, state, setVersion: (v: number) => { version.current = v; }, discard: async () => { clearTimeout(timer.current); unsaved.current = false; if (id && same(mine)) await deleteDraft(id).catch(() => {}); } };
}
