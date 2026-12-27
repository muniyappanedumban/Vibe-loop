// Universal Admin Broadcast (Promotion Centre §05), app side. Asks GET /announcements/pending at the right moments
// (launch, login, Glow/Hush switch, home) and shows them by priority: security → essential → official.
// requireAck items stay until "I understand"; others can be dismissed. Never shown over calls, sign-in or payments
// (they wait), except "security" items which may show anywhere except during an active call.
// Older servers (404) → nothing. The server applies audience, ZoneLock, once-per-account/device and the kill switch.
import { arrows } from '../lib/rtlRules';
import { topEdge } from '../lib/topEdge';
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { MoModal } from '../lib/motion';
import React, { useEffect, useRef, useState } from 'react';
import { Modal, View, Text, Pressable, Linking, ScrollView, Image } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Screen, Header, Card, LoadState } from './UI';
import { dateTime } from '../lib/locale';
import { Icon } from './Icon';
import { call, online, useSession } from '../lib/api';
import { useOutbox } from '../lib/outbox';
import { deviceId } from '../lib/device';
import { quiet, useRoute, openLink, claim, release } from '../lib/guard';
import { askAgain } from '../lib/askOnce';

type Ann = { id: string; version: number; title: string; body: string; media?: string | null; cta?: { label: string; deepLink?: string; url?: string } | null;
  priority: 'security' | 'essential' | 'official'; requireAck: boolean; display: 'modal' | 'banner'; once?: string; expiresAt?: number | null };
const RANK = { security: 0, essential: 1, official: 2 } as const;
const TONE = { security: { bg: '#FDE8EA', fg: '#B42318', label: 'SECURITY' }, essential: { bg: '#FFF4DB', fg: '#8A5A00', label: 'IMPORTANT' }, official: { bg: '#E8ECFF', fg: '#2541B2', label: 'FROM LOOPVIB' } };
let dead = false;

export async function fetchAnnouncements(trigger: 'launch' | 'login' | 'switch' | 'home'): Promise<Ann[]> {
  if (dead || !online()) return [];
  try { const r = await call<Ann[]>('GET', `/announcements/pending?trigger=${trigger}&deviceId=${encodeURIComponent(await deviceId())}`); return (r ?? []).filter(a => !a.expiresAt || a.expiresAt > Date.now()).sort((a, b) => RANK[a.priority] - RANK[b.priority]); }
  catch (e: any) { if (e?.status === 404) dead = true; return []; }
}

export function AnnouncementHost() {
  const active = useSession(s => (s.mode === 'online' ? s.activeId : null)); const module = useSession(s => s.module); const route = useRoute(s => s.name);
  const [queue, setQueue] = useState<Ann[]>([]); const [busy, setBusy] = useState(false); const seen = useRef(new Set<string>()); const lastUser = useRef<string | null>(null);
  const pull = (t: 'launch' | 'login' | 'switch' | 'home') => fetchAnnouncements(t).then(list => setQueue(q => [...q, ...list.filter(a => !seen.current.has(a.id + ':' + a.version) && !q.some(x => x.id === a.id))]));
  useEffect(() => { if (!active) return; pull(lastUser.current && lastUser.current !== active ? 'login' : 'launch'); lastUser.current = active; }, [active]);
  // L348 Universal Reach Queue: a phone that was offline asks again when it reconnects; the server still decides expiry and eligibility,
  // and what was already seen is not shown twice.
  const net = useOutbox(x => x.online); const wasOff = useRef(false);
  useEffect(() => { if (!net) { wasOff.current = true; return; } if (wasOff.current && active) { wasOff.current = false; pull('launch'); } }, [net]);
  const firstModule = useRef(true);
  useEffect(() => { if (firstModule.current) { firstModule.current = false; return; } if (active) pull('switch'); }, [module]);
  useEffect(() => { if (active && (route === 'Home' || route === 'Chats') && askAgain(`ann:home:${active}`, 60_000)) pull('home'); }, [route === 'Home' || route === 'Chats']);      // back on Home within a minute: asked once
  const a = queue[0];
  useEffect(() => { if (a) claim('announcement'); else release('announcement'); }, [a?.id]);
  if (!active || !a) return null;
  if (a.priority !== 'security' ? quiet() : false) return null;  // waits until the user leaves the call/sign-in/payment screen
  const send = async (action: 'ack' | 'dismiss' | 'cta') => {
    setBusy(true); seen.current.add(a.id + ':' + a.version);
    try { await call('POST', `/announcements/${a.id}/ack`, { version: a.version, deviceId: await deviceId(), action }); } catch {} finally { setBusy(false); }
    setQueue(q => q.slice(1));
    if (action === 'cta' && a.cta) openLink(a.cta.deepLink || a.cta.url);
  };
  const t = TONE[a.priority] ?? TONE.official;
  const media = a.media ? (a.media.startsWith('/') ? useSession.getState().apiUrl + a.media : a.media) : null;
  if (a.display === 'banner' && !a.requireAck) return (
    <View pointerEvents="box-none" style={{ position: 'absolute', left: 12, right: 12, top: topEdge(56) }}>
      <View accessibilityRole="alert" style={{ backgroundColor: t.bg, borderRadius: 16, padding: vsp(12), flexDirection: 'row', gap: 10, alignItems: 'flex-start', shadowColor: '#000', shadowOpacity: 0.12, shadowRadius: 10 }}>
        <View style={{ flex: 1 }}><Text style={{ fontSize: vfs(10), fontWeight: '800', color: t.fg, letterSpacing: 0.8 }}>{t.label}</Text><Text style={[T.h3, { color: '#111' }]}>{a.title}</Text><Text style={{ color: '#333', marginTop: 2 }} numberOfLines={3}>{a.body}</Text>
          {a.cta ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => send('cta')} accessibilityRole="link"><Text style={{ color: t.fg, fontWeight: '700', marginTop: 6 }}>{arrows(`${a.cta.label} →`)}</Text></Pressable> : null}</View>
        <Pressable onPress={() => send('dismiss')} accessibilityRole="button" accessibilityLabel={$t("app.components.AnnouncementHost.dismiss", "Dismiss")} hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Icon name="close" size={18} color="#333" /></Pressable>
      </View>
    </View>);
  return (
    <MoModal visible transparent animationType="fade" onRequestClose={() => { if (!a.requireAck) send('dismiss'); }}>
      <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.55)', justifyContent: 'center', padding: vsp(20) }}>
        <View accessibilityViewIsModal style={{ backgroundColor: C.surface ?? '#fff', borderRadius: 24, padding: vsp(20), maxHeight: '85%' }}>
          <View style={{ alignSelf: 'flex-start', backgroundColor: t.bg, borderRadius: 8, paddingHorizontal: vsp(8), paddingVertical: vsp(4) }}><Text style={{ fontSize: vfs(10), fontWeight: '800', color: t.fg, letterSpacing: 0.8 }}>{t.label}</Text></View>
          <ScrollView style={{ marginTop: 10 }}>
            <Text style={T.h2}>{a.title}</Text>
            {media ? <Image source={{ uri: media }} style={{ height: 160, borderRadius: 14, marginTop: 10 }} resizeMode="cover" /> : null}
            <Text style={[T.body, { marginTop: 8, lineHeight: 21 }]}>{a.body}</Text>
          </ScrollView>
          {a.cta ? <Btn kind="ghost" title={a.cta.label} style={{ marginTop: S.md }} onPress={() => send('cta')} /> : null}
          <Btn title={busy ? 'Saving…' : a.requireAck ? 'I understand' : 'Close'} icon="check" disabled={busy} style={{ marginTop: 10 }} onPress={() => send(a.requireAck ? 'ack' : 'dismiss')} />
          {queue.length > 1 ? <Text style={[T.small, { marginTop: 8, textAlign: 'center' }]}>{queue.length - 1} {$t("app.components.AnnouncementHost.more", "more")}</Text> : null}
        </View>
      </View>
    </MoModal>
  );
}

/** UX gap 10 (features.pastAnnouncements, OFF; the server says 404 then): the messages from LoopVib this person saw before, and the ones
 *  meant for them now, newest first. Reached from Settings and Help. Read-only: opening one here records nothing. */
type Past = { id: string; version: number; title: string; body: string; priority: Ann['priority']; media?: string | null; cta?: Ann['cta']; at: number; expired: boolean;
  seen: { version: number; action: 'ack' | 'dismiss' | 'cta'; at: number; older: boolean } | null };
export function PastAnnouncements() {
  const [items, setItems] = useState<Past[] | null>(null); const [err, setErr] = useState<string | null>(null); const [open, setOpen] = useState<string | null>(null);
  const load = () => { setErr(null); call<{ items: Past[] }>('GET', '/announcements/past').then(r => setItems(r.items ?? [])).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(load, []);
  const said = (p: Past) => !p.seen ? $t('app.components.AnnouncementHost.past_new', 'Not read yet')
    : (p.seen.action === 'ack' ? $t('app.components.AnnouncementHost.past_ack', 'You said you understand') : p.seen.action === 'cta' ? $t('app.components.AnnouncementHost.past_cta', 'You opened it') : $t('app.components.AnnouncementHost.past_closed', 'You closed it'))
      + ' · ' + dateTime(p.seen.at) + (p.seen.older ? ' · ' + $t('app.components.AnnouncementHost.past_changed', 'changed since') : '');
  return (
    <Screen onRefresh={online() ? async () => load() : undefined}>
      <Header title={$t('app.components.AnnouncementHost.past_title', 'Messages from LoopVib')} sub={$t('app.components.AnnouncementHost.past_sub', 'What we told you before')} />
      {!items ? <LoadState loading={!err} err={err} onRetry={load} offline={!online()} />
        : !items.length ? <LoadState empty={$t('app.components.AnnouncementHost.past_none', 'No messages from LoopVib yet.')} />
        : items.map(p => { const t = TONE[p.priority] ?? TONE.official; const on = open === p.id; return (
          <Card holds key={p.id} style={{ marginBottom: 10 }} onPress={() => setOpen(on ? null : p.id)}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <View style={{ backgroundColor: t.bg, borderRadius: 8, paddingHorizontal: vsp(8), paddingVertical: vsp(3) }}><Text style={{ fontSize: vfs(10), fontWeight: '800', color: t.fg, letterSpacing: 0.8 }}>{t.label}</Text></View>
              {p.expired ? <Text style={[T.tiny, { color: C.inkSoft }]}>{$t('app.components.AnnouncementHost.past_ended', 'Ended')}</Text> : null}
              <View style={{ flex: 1 }} /><Icon name="chevron" size={14} color={C.inkSoft} />
            </View>
            <Text style={[T.h3, { marginTop: 6 }]} accessibilityRole="header">{p.title}</Text>
            <Text style={[T.body, { marginTop: 4 }]} numberOfLines={on ? undefined : 2}>{p.body}</Text>
            {on && p.cta && !p.expired ? <Pressable onPress={() => openLink(p.cta!.deepLink || p.cta!.url)} accessibilityRole="link" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: t.fg, fontWeight: '700' }}>{arrows(`${p.cta.label} →`)}</Text></Pressable> : null}
            <Text style={[T.small, { marginTop: 6, color: C.inkSoft }]}>{said(p)}</Text>
          </Card>); })}
    </Screen>
  );
}
