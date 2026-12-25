// Shared pieces of the 21 new features (owner's yes, 26 Dec 2026; backend/app/ideas26.py). Every one is OFF until the admin switches it on.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online, useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { same, scope } from '../lib/accountScope';
import { Avatar, Btn, Card, Header, LoadState, Screen, useToast } from '../components/UI';
import { C, S, T } from '../theme/tokens';

export type Who = { id: string; name: string; handle?: string; hue?: number; avatar?: string | null } | null;
export const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm };
export const line = { flexDirection: 'row' as const, alignItems: 'center' as const, gap: S.sm };
export const wordsOf = (e: any): string => e?.message || $t('app.ideas.kit.failed', 'Not done. Try again.');

/** Reads a path for the account in use. An answer that comes after the account changed is dropped; the last good answer stays while it is read again. */
export function useRead<X>(path: string | null) {
  const me = useSession(s => s.activeId); const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const turn = useRef(0);
  const load = useCallback(async () => {
    if (!path || !online()) return; const who = scope(), n = ++turn.current; setBusy(true); setErr(null);
    try { const r = await call<X>('GET', path); if (same(who) && n === turn.current) setD(r); } catch (e) { if (same(who) && n === turn.current) setErr(wordsOf(e)); } finally { if (n === turn.current) setBusy(false); }
  }, [path]);
  useEffect(() => { setD(null); void load(); return () => { turn.current++; }; }, [load, me]);
  return { d, setD, err, busy, load };
}

/** One action at a time; the words of what went wrong are shown. */
export function useDo() {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const now = useRef(false);
  const run = async <X,>(f: () => Promise<X>, ok?: string, then?: (x: X) => void) => {
    if (now.current) return; now.current = true; setBusy(true); const who = scope();
    try { const x = await f(); if (same(who)) { then?.(x); if (ok) show(ok); } } catch (e) { show(wordsOf(e), 'err'); } finally { now.current = false; setBusy(false); }
  };
  return { run, busy, toast, show };
}

/** The frame of a page: title, pull to read again, and what to say while nothing is there. */
export function Page({ title, sub, read, toast, children, right }: { title: string; sub?: string; read?: { d: any; err: string | null; busy: boolean; load: () => Promise<void> }; toast?: React.ReactNode; children?: React.ReactNode; right?: React.ReactNode }) {
  return <View style={{ flex: 1 }}><Screen onRefresh={read ? read.load : undefined}><Header title={title} sub={sub} right={right} />
    {read && !read.d ? <LoadState loading={read.busy} err={read.err} offline={!online()} onRetry={read.load} /> : <View style={{ gap: S.md }}>{children}</View>}</Screen>{toast}</View>;
}
export const Note = ({ children }: { children: React.ReactNode }) => <Text style={T.small}>{children}</Text>;
export const Head = ({ children }: { children: React.ReactNode }) => <Text accessibilityRole="header" style={T.h3}>{children}</Text>;
export function Person({ who, sub, right }: { who: Who; sub?: string; right?: React.ReactNode }) {
  if (!who) return null;
  return <View style={line}><Avatar name={who.name} hue={who.hue} uri={who.avatar} size={36} /><View style={{ flex: 1, minWidth: 0 }}><Text style={[T.body, { fontWeight: '700', color: C.ink }]} numberOfLines={1}>{who.name}</Text>{sub ? <Text style={T.small}>{sub}</Text> : null}</View>{right}</View>;
}
/** A question before something that can't be undone or that others see. */
export function Sure({ words, yes, onYes, onNo, busy }: { words: string; yes: string; onYes: () => void; onNo: () => void; busy?: boolean }) {
  return <Card style={{ gap: S.sm }}><Text accessibilityRole="alert" style={T.body}>{words}</Text><View style={wrap}><Btn small title={yes} disabled={busy} onPress={onYes} /><Btn small kind="ghost" title={$t('app.ideas.kit.no', 'No')} onPress={onNo} /></View></Card>;
}
