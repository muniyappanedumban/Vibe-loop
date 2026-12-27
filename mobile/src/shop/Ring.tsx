// Orders that ring (server ring.py; shop + shopRing, OFF): one part for drivers and stores. While LoopVib is open the same ring fills the app; with the phone locked Android does it (plugins/withOrderRing).
// A store or driver page that answers calls nothing here: the server stops every phone when somebody answers.
import React, { useCallback, useEffect, useState } from 'react';
import { AppState, Linking, Platform, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Row, ToggleRow } from '../components/UI';
import { MoModal } from '../lib/motion';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig, useShownLang, useSwitch } from '../lib/config';
import { loadReadAloud, readRing, setReadAloud, useReadAloud } from '../lib/readAloud';
import { onEvent } from '../lib/realtime';
import { nowRinging, ringLeft, type Ring } from './ringRules';

const K = 'app.shop.Ring.';
const lifts = (x: any) => x.cfg.features.lift === true && x.cfg.features.liftRing === true, shops = (x: any) => x.cfg.features.shop === true && x.cfg.features.shopRing === true;
const calls = (x: any) => x.cfg.features.calls === true && x.cfg.features.callRinging === true;      // a call to a phone that was away (chat/CallHost shows the calls of an open app)
export const useRingOn = () => useConfig(x => shops(x) || lifts(x));
/** The phone's own ringing notice of this order goes away (the name VlRing.kt gave it). */
const hush = (id: string) => { if (Platform.OS !== 'web') try { require('expo-notifications').dismissNotificationAsync(`ring-${id}`).catch(() => {}); } catch {} };

export function RingHost({ navRef }: { navRef: any }) {
  const orders = useRingOn(), on = useConfig(calls) || orders, me = useSession(s => s.activeId); const [list, setList] = useState<Ring[]>([]), [now, setNow] = useState(Date.now());
  const load = useCallback(() => { if (AppState.currentState === 'active') call<{ items: Ring[] }>('GET', '/me/rings').then(r => { setNow(Date.now()); setList(r.items); }).catch(() => { if (AppState.currentState === 'active') setTimeout(() => load(), 20_000); }); }, []);      // a failed look is tried again in 20 s; nothing is shown, the person asked for nothing
  useEffect(() => { setList([]); if (!on || !me) return; load(); const a = AppState.addEventListener('change', s => { if (s === 'active') load(); });
    const b = onEvent('ring.start', (e: any) => { if (e?.ring?.id) { setNow(Date.now()); setList(l => [...l.filter(x => x.id !== e.ring.id), e.ring]); } }), c = onEvent('ring.stop', (e: any) => { hush(String(e?.id)); setList(l => l.filter(x => x.id !== e?.id)); });
    return () => { a.remove(); b(); c(); }; }, [on, me, load]);
  useEffect(() => { if (!list.length) return; const t = setInterval(() => setNow(Date.now()), 500); return () => clearInterval(t); }, [list.length > 0]);
  const r = on ? nowRinging(list, now) : null, lang = useShownLang(), rid = r?.what === 'call' ? undefined : r?.id; useEffect(() => (rid ? readRing(rid, lang) : undefined), [rid, lang]); if (!r) return null;
  const drop = () => { hush(r.id); setList(l => l.filter(x => x.id !== r.id)); };
  const open = () => { drop(); if (navRef?.isReady?.()) navRef.navigate(r.route, r.params); };
  const later = () => { drop(); call('POST', `/me/rings/${encodeURIComponent(r.id)}/quiet`).catch(() => {}); };
  return <MoModal visible transparent={false} animationType="slide" onRequestClose={later}><SafeAreaView style={{ flex: 1, backgroundColor: C.bg }}><View style={{ flex: 1, padding: S.lg, justifyContent: 'center', width: '100%', maxWidth: 560, alignSelf: 'center' }}>
    <View style={{ flex: 1, justifyContent: 'center' }}><Text accessibilityRole="header" accessibilityLiveRegion="assertive" style={[T.h1, { textAlign: 'center' }]}>{r.what === 'call' ? $t(K + 'call', 'Somebody is calling you') : r.what === 'lift' ? $t(K + 'lift', 'Somebody asks for you') : r.what === 'job' ? $t(K + 'job', 'New delivery') : $t(K + 'order', 'New order')}</Text>
      <Text style={[T.body, { textAlign: 'center', marginTop: S.sm }]}>{$t(K + 'left', 'Answer in {t}').replace('{t}', ringLeft(r, now))}</Text></View>
    <Btn title={$t(K + 'open', 'Open')} onPress={open} /><Btn kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'later', 'Not now')} onPress={later} /></View></SafeAreaView></MoModal>;
}

/** May Android fill the locked screen? null: not asked of this phone (iPhone, web, an older app). */
function canFill(): boolean | null { if (Platform.OS !== 'android') return null; try { const { File, Paths } = require('expo-file-system'); const f = new File(Paths.document, 'vl-ring.json'); return f.exists ? JSON.parse(f.textSync()).full === true : null; } catch { return null; } }
/** For the settings of a store and of a driver: says what this phone does, and asks for the full screen by the person's tap. */
export function RingSetup({ lift, call: forCalls }: { lift?: boolean; call?: boolean } = {}) {
  const on = useConfig(x => (forCalls ? calls(x) : lift ? lifts(x) : shops(x))); const [full, setFull] = useState(canFill); useEffect(() => { let t: any; const a = AppState.addEventListener('change', s => { if (s === 'active') t = setTimeout(() => setFull(canFill()), 600); }); return () => { clearTimeout(t); a.remove(); }; }, []);
  if (!on || Platform.OS === 'web') return null;
  return <Card style={{ marginBottom: S.sm }}><Row icon="bell" title={full === false ? $t(K + 'allow', 'Fill the screen when it rings') : $t(K + 'rings', 'It rings until you answer')}
    sub={full === false ? $t(K + 'allow_why', 'Android asks you for this. Without it you get a loud notification.') : full ? $t(K + 'full_yes', 'Also on a locked phone. No name or address is shown there.') : $t(K + 'loud', 'You get a loud notification. No name or address is shown.')}
    onPress={full === false ? () => { Linking.openURL('loopvibring://setup').catch(() => {}); } : undefined} /></Card>;
}
/** "Read it aloud", for the same settings: this phone, this person. */
export function ReadAloudRow() {
  const on = useRingOn(), sw = useSwitch('readAloud'), me = useSession(s => s.activeId), v = useReadAloud(); useEffect(() => { if (on && sw) loadReadAloud(); }, [on, sw, me]);
  if (!on || !sw || Platform.OS === 'web' || v.who !== me || v.on === null) return null;
  return <Card style={{ marginBottom: S.sm }}><ToggleRow label={$t(K + 'aloud', 'Read new orders aloud')} value={v.on} onChange={setReadAloud} /><Text style={T.small}>{$t(K + 'aloud_sub', 'While LoopVib is open. Never a name or a door.')}</Text></Card>;
}
