// Draftbox client: autosave the composer to the server (PUT /me/drafts/{id}) so a draft follows you to another device.
// Saves are debounced; each save carries the version we last saw, so an edit made on another device is detected (409)
// and the newer copy is offered instead of silently overwritten. Off when features.drafts is off or the user is offline.
import { useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, online, onForgetAccount, useSession } from './api';
import { useConfig, useFeature } from './config';
import { uid } from './util';
import { signChange } from '../handy/lib/core';
import { handyOn } from '../handy/store';
import { LOCAL_KEY, FORM_KEY, FORMS, formWorth, type LocalDraft } from './draftLocal';
export { worthOffering, sameDraft, RECOVER_FOR_MS, type LocalDraft } from './draftLocal'; import { browserFiles, dropFiles, keepFiles, openFiles } from './draftFiles'; const WEB = Platform.OS === 'web';

export type DraftBody = Record<string, any>;
export type Draft = { id: string; kind: 'post' | 'thought' | 'story'; title: string; body: DraftBody; view?: Record<string, string>; version: number; device: string; createdAt: number; updatedAt: number };
export const DEVICE = `${Platform.OS}`;

export const listDrafts = () => call<{ items: Draft[]; max: number }>('GET', '/me/drafts');
export const renameDraft = (id: string, name: string) => call<Draft>('PATCH', `/me/drafts/${id}`, { name });   // features.draftsManage
export const copyDraft = (id: string) => call<Draft>('POST', `/me/drafts/${id}/copy`, {});
export const deleteDraft = (id: string) => call('DELETE', `/me/drafts/${id}`);

/** Only what changed, when that is much shorter than the whole text. null: send all of it. */
export const shortSave = (had: string | null, now: string) => { if (had === null || now.length < 300 || !handyOn('fast-send-only-the-change')) return null; const c = signChange(had, now); return c.put.length + 60 < now.length ? c : null; };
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
  const sent = useRef<string | null>(null);      // the words the server has, for "Send only the change" (Handy answers, OFF)
  const push = async (): Promise<'saved' | 'conflict' | 'off' | 'error' | 'skipped'> => {
    while (flight.current) { await flight.current.catch(() => {}); }   // each save waits its turn (a loop: two waiters must not start together)
    const L = latest.current; if (!on || !online() || !L.worthSaving) return 'skipped';
    const did = idRef.current ?? uid('dr'); idRef.current = did; if (!id) setId(did);
    setState('saving');
    const run = (async (): Promise<'saved' | 'conflict' | 'off' | 'error'> => {
    try {
      const words = typeof L.body.text === 'string' ? L.body.text : '', small = version.current ? shortSave(sent.current, words) : null; const put = (b: object) => call<Draft>('PUT', `/me/drafts/${did}`, { kind: L.kind, body: L.body, baseVersion: version.current ?? undefined, device: DEVICE, ...b });
      const d = small ? await put({ body: { ...L.body, text: '' }, textChange: small }).catch(e => { if (e?.status !== 422) throw e; return put({}); }) : await put({});      // 422: the server's words are other ones, so it gets all of them
      version.current = d.version; sent.current = words; setState('saved'); return 'saved';
    } catch (e: any) {
      if (e?.status === 409 && e?.body?.current) { version.current = e.body.current.version; sent.current = null; setState('conflict'); L.onConflict?.(e.body.current); return 'conflict'; }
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
  return { draftId: id, state, saveNow, /** go on with a draft that is already saved, before anything new was */ adopt: (did: string, v: number) => { if (idRef.current) return; idRef.current = did; version.current = v; sent.current = null; setId(did); }, setVersion: (v: number) => { version.current = v; sent.current = null; }, discard: async () => { clearTimeout(timer.current); clearLocal(COMPOSE); if (id) await deleteDraft(id).catch(() => {}); } };      // posted or thrown away: the device copy goes too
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
export const clearLocal = (kind: string) => { stopped = Date.now(); if (WEB) dropFiles(browserFiles, me()).catch(() => {}); return AsyncStorage.removeItem(LOCAL_KEY(kind, me())).catch(() => {}); };
onForgetAccount(id => { if (WEB) dropFiles(browserFiles, id).catch(() => {}); AsyncStorage.removeItem(LOCAL_KEY(COMPOSE, id)).catch(() => {}); for (const f of FORMS) AsyncStorage.removeItem(FORM_KEY(f, id)).catch(() => {}); });      // the account is gone from this phone: so are its copies

/** Keep the composer on the device while it is worth saving; nothing while the switch is off. */
export function useLocalCopy(kind: string, body: DraftBody, media: LocalDraft['media'], worthSaving: boolean, draftId?: string) {
  const on = useConfig(c => (c.cfg.features as any).draftsRecovery === true);
  const timer = useRef<any>(null); const key = JSON.stringify([body, media, draftId]);
  useEffect(() => {
    if (!on || !worthSaving) return;
    clearTimeout(timer.current);
    const changed = Date.now(), who = me();      // the account as it was when the words changed: a switch within 400 ms can't move them to another account
    timer.current = setTimeout(() => { if (stopped >= changed || me() !== who) return; AsyncStorage.setItem(LOCAL_KEY(kind, who), JSON.stringify({ kind, body, media, draftId, at: Date.now() } satisfies LocalDraft)).catch(() => {});
      if (WEB) keepFiles(browserFiles, who, media.map(m => m.uri), async u => (await fetch(u)).blob(), () => stopped < changed).catch(() => {}); }, 400);
    return () => clearTimeout(timer.current);
  }, [key, kind, worthSaving, on]);
  return on;
}

/** The media of a device copy that is still on this phone (in a browser: kept by draftFiles), and how many are gone (said plainly to the person). */
export async function stillHere(media: LocalDraft['media']): Promise<{ kept: LocalDraft['media']; gone: number }> {
  if (WEB) return openFiles(browserFiles, me(), media, b => URL.createObjectURL(b), u => fetch(u)).catch(() => ({ kept: [], gone: media.length }));
  const FileCls: any = require('expo-file-system').File;
  const kept = media.filter(m => { try { return new FileCls(m.uri).exists === true; } catch { return false; } });
  return { kept, gone: media.length - kept.length };
}

/** UX gap 16 (features.formResume, OFF): a long form keeps what was typed on this phone and starts where the person stopped.
 *  ready: the form has its own starting values (a server answer, if any) so the kept copy goes on top of them. worth: there is something to keep.
 *  clear() once it is sent (or the person starts over). Switch OFF: nothing is read or written. */
export function useFormResume<T>(form: (typeof FORMS)[number], value: T, ready: boolean, worth: boolean, apply: (v: T) => void) {
  const on = useConfig(c => (c.cfg.features as any).formResume === true);
  const [resumed, setResumed] = useState(false); const [loaded, setLoaded] = useState(false); const timer = useRef<any>(null); const stop = useRef(0); const asked = useRef(false); const done = useRef(false);
  const applyNow = useRef(apply); applyNow.current = apply;
  useEffect(() => {
    if (!on || !ready || asked.current) return; asked.current = true; const who = me();
    AsyncStorage.getItem(FORM_KEY(form, who)).then(v => { const d = v ? JSON.parse(v) : null; if (formWorth<T>(d, Date.now()) && me() === who) { applyNow.current(d.value); setResumed(true); } })
      .catch(() => {}).finally(() => setLoaded(true));
  }, [on, ready]);
  const key = JSON.stringify(value);
  useEffect(() => {
    if (!on || !loaded || !worth || done.current) return;
    clearTimeout(timer.current); const changed = Date.now(), who = me();
    timer.current = setTimeout(() => { if (done.current || stop.current >= changed || me() !== who) return; AsyncStorage.setItem(FORM_KEY(form, who), JSON.stringify({ value, at: Date.now() })).catch(() => {}); }, 500);
    return () => clearTimeout(timer.current);
  }, [key, on, loaded, worth]);
  /** Sent: nothing more is kept on this screen. startOver: the person keeps typing on an empty form, which is kept again. */
  const clear = (startOver = false) => { done.current = !startOver; stop.current = Date.now(); clearTimeout(timer.current); setResumed(false); return AsyncStorage.removeItem(FORM_KEY(form, me())).catch(() => {}); };
  return { on, resumed, clear };
}
