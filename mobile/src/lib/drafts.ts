// Draftbox client: autosave the composer to the server (PUT /me/drafts/{id}) so a draft follows you to another device.
// Saves are debounced; each save carries the version we last saw, so an edit made on another device is detected (409)
// and the newer copy is offered instead of silently overwritten. Off when features.drafts is off or the user is offline.
import { useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, online, onForgetAccount, useSession } from './api';
import { useConfig, useFeature } from './config';
import { uid } from './util';
import { LOCAL_KEY, type LocalDraft } from './draftLocal';
export { worthOffering, RECOVER_FOR_MS, type LocalDraft } from './draftLocal';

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
  useEffect(() => {
    if (first.current) { first.current = false; return; }  // don't save what we just loaded
    if (!on || !online() || !worthSaving) return;
    clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      const did = id ?? uid('dr'); if (!id) setId(did);
      setState('saving');
      try {
        const d = await call<Draft>('PUT', `/me/drafts/${did}`, { kind, body, baseVersion: version.current ?? undefined, device: DEVICE });
        version.current = d.version; setState('saved');
      } catch (e: any) {
        if (e?.status === 409 && e?.body?.current) { version.current = e.body.current.version; setState('conflict'); onConflict?.(e.body.current); }
        else if (e?.status === 403) setState('off');
        else setState('error');
      }
    }, 1500);
    return () => clearTimeout(timer.current);
  }, [key, kind, worthSaving, on]);
  return { draftId: id, state, setVersion: (v: number) => { version.current = v; }, discard: async () => { clearTimeout(timer.current); clearLocal(COMPOSE); if (id) await deleteDraft(id).catch(() => {}); } };      // posted or thrown away: the device copy goes too
}


// ---- R187 section 17 (bg vibeloop4): a copy on the device, so a draft survives a close, a crash, a restart or no network ----
// Behind features.draftsRecovery (strictly true; OFF). Written on every change (debounced), whatever the network and whatever
// features.drafts says; the server draft above is unchanged. Opening the composer offers "Continue where you left off?".
// The copy keeps the local file addresses too, so the photos come back on the same phone; a file that is gone is said plainly.
export async function readLocal(kind: string): Promise<LocalDraft | null> {
  try { const v = await AsyncStorage.getItem(LOCAL_KEY(kind, me())); return v ? JSON.parse(v) as LocalDraft : null; } catch { return null; }
}
export const COMPOSE = 'compose';      // one device copy for the composer, whatever its mode (the mode is in the body)
const me = () => useSession.getState().activeId;
let stopped = 0;      // a discard after the last change: a pending copy must not write the posted draft back (editor engine LOW 2)
export const clearLocal = (kind: string) => { stopped = Date.now(); return AsyncStorage.removeItem(LOCAL_KEY(kind, me())).catch(() => {}); };
onForgetAccount(id => { AsyncStorage.removeItem(LOCAL_KEY(COMPOSE, id)).catch(() => {}); });      // the account is gone from this phone: so is its copy

/** Keep the composer on the device while it is worth saving; nothing while the switch is off. */
export function useLocalCopy(kind: string, body: DraftBody, media: LocalDraft['media'], worthSaving: boolean, draftId?: string) {
  const on = useConfig(c => (c.cfg.features as any).draftsRecovery === true);
  const timer = useRef<any>(null); const key = JSON.stringify([body, media, draftId]);
  useEffect(() => {
    if (!on || !worthSaving) return;
    clearTimeout(timer.current);
    const changed = Date.now(), who = me();      // the account as it was when the words changed: a switch within 400 ms can't move them to another account
    timer.current = setTimeout(() => { if (stopped >= changed || me() !== who) return; AsyncStorage.setItem(LOCAL_KEY(kind, who), JSON.stringify({ kind, body, media, draftId, at: Date.now() } satisfies LocalDraft)).catch(() => {}); }, 400);
    return () => clearTimeout(timer.current);
  }, [key, kind, worthSaving, on]);
  return on;
}

/** The media of a device copy that is still on this phone, and how many are gone (said plainly to the person). */
export function stillHere(media: LocalDraft['media']): { kept: LocalDraft['media']; gone: number } {
  let FileCls: any = null; try { FileCls = require('expo-file-system').File; } catch { /* web: keep the addresses as they are */ }
  const kept = media.filter(m => { if (!FileCls) return true; try { return new FileCls(m.uri).exists === true; } catch { return false; } });
  return { kept, gone: media.length - kept.length };
}
