// Hush composer drafts (curated #003): a half-typed message survives leaving the chat or an app restart.
// Stored ONLY on this device, in the OS secure store (Keychain / Keystore) — never sent to the server, because Hush
// messages may be end-to-end encrypted. One draft per account + chat, cleared when sent or emptied, dropped after 7 days.
// Web keeps it in sessionStorage (gone when the tab closes).
import { useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import { useSession } from '../lib/api';

const MAX = 4000; const TTL = 7 * 86_400_000;
const key = (conv: string) => `vl_draft_${(useSession.getState().activeId ?? 'anon').replace(/[^\w.-]/g, '_')}_${conv.replace(/[^\w.-]/g, '_')}`.slice(0, 120);
const web = () => (globalThis as any).sessionStorage as Storage | undefined;

async function read(conv: string): Promise<string> {
  try {
    const raw = Platform.OS === 'web' ? web()?.getItem(key(conv)) ?? null : await SecureStore.getItemAsync(key(conv));
    if (!raw) return '';
    const d = JSON.parse(raw) as { t: string; at: number };
    if (!d?.t || Date.now() - d.at > TTL) { await write(conv, ''); return ''; }
    return d.t;
  } catch { return ''; }
}
async function write(conv: string, text: string) {
  try {
    const k = key(conv); const v = text.trim() ? JSON.stringify({ t: text.slice(0, MAX), at: Date.now() }) : null;
    if (Platform.OS === 'web') { v ? web()?.setItem(k, v) : web()?.removeItem(k); return; }
    v ? await SecureStore.setItemAsync(k, v) : await SecureStore.deleteItemAsync(k);
  } catch { /* storage unavailable: drafts are best-effort */ }
}

/** Restores the draft for `conv` into the composer once, then saves edits (debounced). Pass paused=true while editing a sent message. */
export function useComposerDraft(conv: string | undefined, text: string, setText: (t: string) => void, paused: boolean) {
  const loaded = useRef<string | null>(null); const t = useRef<any>(null); const [back, setBack] = useState(0);
  useEffect(() => {
    if (!conv) return; loaded.current = null;
    read(conv).then(d => { loaded.current = conv; if (d) { setText(d); setBack(n => n + 1); } });
    return () => clearTimeout(t.current);
  }, [conv]);
  useEffect(() => {
    if (!conv || paused || loaded.current !== conv) return;
    clearTimeout(t.current); t.current = setTimeout(() => write(conv, text), text ? 600 : 0);  // emptied (sent / cleared) → delete now
  }, [conv, text, paused]);
  return back;      // counts the drafts put back, for hush.draft_restored
}
export const clearComposerDraft = (conv: string) => write(conv, '');
/** Only whether this chat has a draft on this phone (the chat list's Draft label, features.draftLabel); its words stay where they are. */
export const hasComposerDraft = async (conv: string): Promise<boolean> => !!(await read(conv));
