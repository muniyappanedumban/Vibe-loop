// Creator Passport (owner spec §15, vlq #331): Glow / Hush / combined profile card with a QR to the public profile.
// Server truth only (/me/passport): the verified mark shows only when the account really is verified. Never an ID:
// no ID-style fields, and the card carries the server's "not an identity document" line. Behind features.creatorPassport.
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, StyleSheet, Animated, Easing, Platform, Linking, Share } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Btn, Segmented, useToast } from '../components/UI';
import { call, online, useSession } from '../lib/api';
import { useFeature } from '../lib/config';
import * as Motion from '../lib/motion';

type Variant = 'glow' | 'hush' | 'combined';
const ACCENT: Record<Variant, string> = { glow: '#C13CA8', hush: '#0E8C8C', combined: '#5B3FD6' };
const LABEL: Record<Variant, string> = { glow: 'Glow creator card', hush: 'Hush card', combined: 'Hush + Glow card' };

async function savePdf(variant: Variant) {
  const { apiUrl, token } = useSession.getState(); const path = `/me/passport.pdf?variant=${variant}`;
  if (Platform.OS === 'web') {
    const r = await fetch(apiUrl + path, { headers: { authorization: `Bearer ${token}` } }); if (!r.ok) throw new Error(`PDF failed (${r.status})`);
    const url = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = url; a.download = 'vibeloop-card.pdf'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 4000); return 'Downloaded';
  }
  const { File, Directory, Paths } = require('expo-file-system');
  const f = await File.downloadFileAsync(apiUrl + path, new Directory(Paths.document), { headers: { authorization: `Bearer ${token}` } });
  await Linking.openURL(f.uri).catch(() => {});
  return 'Saved to the app’s files';
}

export function Passport() {
  const on = useFeature('creatorPassport'); const { toast, show } = useToast(); const rm = Motion.useReduceMotion();
  // Motion switches (owner-approved catalogue): glow.creator_passport (flip-in) and glow.passport_qr. useMotion lands with
  // the motion foundation branch; until then fall back to Reduce Motion only.
  const um = (Motion as any).useMotion as undefined | ((k: string) => boolean);
  const flipOn = um ? um('glow.creator_passport') : !rm; const qrOn = um ? um('glow.passport_qr') : !rm; const reduce = !flipOn;
  const [variant, setVariant] = useState<Variant>('glow'); const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const spin = useRef(new Animated.Value(0)).current; const qrTrace = useRef(new Animated.Value(qrOn ? 0 : 1)).current;
  useEffect(() => { if (!qrOn) { qrTrace.setValue(1); return; } qrTrace.setValue(0);
    Animated.timing(qrTrace, { toValue: 1, duration: 900, delay: 500, easing: Easing.inOut(Easing.quad), useNativeDriver: true }).start(); }, [qrOn, variant]);
  useEffect(() => { if (!on || !online()) return; setD(null); setErr(null);
    call<any>('GET', `/me/passport?variant=${variant}`).then(setD).catch(e => setErr(e.message ?? 'Could not load your card')); }, [variant, on]);
  useEffect(() => { if (!d || reduce) return; spin.setValue(0);
    Animated.timing(spin, { toValue: 1, duration: 700, easing: Easing.out(Easing.cubic), useNativeDriver: true }).start(); }, [d, reduce]);
  if (!on) return <Screen><Header title="Creator Passport" /><Text style={T.small}>Creator Passport isn’t available right now.</Text></Screen>;
  if (!online()) return <Screen><Header title="Creator Passport" /><Text style={T.small}>Sign in to see your card.</Text></Screen>;
  const link: string = d?.link || '';  // server sends a link only when the profile is publicly visible
  const style = reduce ? undefined : { opacity: spin, transform: [{ rotateY: spin.interpolate({ inputRange: [0, 1], outputRange: ['70deg', '0deg'] }) }, { scale: spin.interpolate({ inputRange: [0, 1], outputRange: [0.92, 1] }) }] };
  return (
    <Screen>
      <Header title="Creator Passport" sub="A card to share your profile" />
      <Segmented value={variant} onChange={setVariant} options={[{ key: 'glow', label: 'Glow' }, { key: 'hush', label: 'Hush' }, { key: 'combined', label: 'Both' }]} />
      {err ? <Text style={[T.small, { color: C.danger, marginTop: S.md }]}>{err}</Text> : null}
      {d ? <Animated.View style={[s.card, { borderColor: ACCENT[variant] }, style]} accessibilityLabel={`${LABEL[variant]} for ${d.name}`}>
        <View style={[s.blob, { backgroundColor: ACCENT[variant] }]} />
        <Text style={s.brand}>VibeLoop</Text><Text style={s.kind}>{LABEL[variant]}</Text>
        <Text style={s.name} numberOfLines={1}>{d.name}</Text>
        <Text style={s.handle}>{d.handle}{d.verified ? '  · verified' : ''}</Text>
        {d.bio ? <Text style={s.bio} numberOfLines={3}>{d.bio}</Text> : null}
        {d.glow ? <View style={s.stats}>{(['followers', 'following', 'posts'] as const).map(k =>
          <View key={k}><Text style={s.num}>{Number(d.glow[k]).toLocaleString('en-IN')}</Text><Text style={s.lbl}>{k}</Text></View>)}</View> : null}
        {d.hush?.chatBio ? <Text style={s.bio} numberOfLines={2}>{d.hush.chatBio}</Text> : null}
        {link ? <Animated.View style={[s.qr, { opacity: qrTrace, transform: [{ scale: qrTrace.interpolate({ inputRange: [0, 1], outputRange: [0.85, 1] }) }] }]}><QRCode value={link} size={104} color="#0E1838" backgroundColor="#fff" /></Animated.View> : null}
        <Text style={s.disc}>{d.disclaimer}</Text>
      </Animated.View> : !err ? <Text style={[T.small, { marginTop: S.md }]}>Loading your card…</Text> : null}
      {d ? <View style={{ gap: S.sm, marginTop: S.md }}>
        {link ? <Btn title="Share profile link" onPress={() => Share.share({ message: `${d.name} on VibeLoop: ${link}`, url: link }).catch(() => {})} /> : <Text style={T.small}>Your profile isn’t public, so the card has no link or QR.</Text>}
        <Btn title="Save as PDF" kind="ink" onPress={async () => { try { show(await savePdf(variant)); } catch (e: any) { show(e.message, 'err'); } }} />
        <Text style={T.small}>Saving the card as an image needs an app update; use PDF for now.</Text>
      </View> : null}
      {toast}
    </Screen>
  );
}

const s = StyleSheet.create({
  card: { marginTop: S.md, borderRadius: 28, backgroundColor: '#0E1838', padding: 22, minHeight: 420, overflow: 'hidden', borderWidth: 2 },
  blob: { position: 'absolute', right: -60, top: -60, width: 200, height: 200, borderRadius: 100, opacity: 0.9 },
  brand: { color: '#fff', fontSize: 20, fontWeight: '800' }, kind: { color: '#fff', fontSize: 12, marginTop: 2 },
  name: { color: '#fff', fontSize: 26, fontWeight: '800', marginTop: 60 }, handle: { color: '#fff', fontSize: 13, marginTop: 4 },
  bio: { color: '#C9CEE0', fontSize: 12, marginTop: 10, lineHeight: 17 },
  stats: { flexDirection: 'row', gap: 28, marginTop: 18 }, num: { color: '#fff', fontSize: 18, fontWeight: '800' }, lbl: { color: '#C9CEE0', fontSize: 10 },
  qr: { position: 'absolute', right: 18, bottom: 40, backgroundColor: '#fff', padding: 6, borderRadius: 10 },
  disc: { position: 'absolute', left: 22, bottom: 14, color: '#8A91AA', fontSize: 9 },
});
