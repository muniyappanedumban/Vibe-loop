import { t as $t } from '../lib/config';
import { vfs, vsp } from '../theme/tokens';
import { glowShown, hushShown } from '../lib/sides';
import { Ev } from '../lib/motionEvent';
import { OffNote } from '../components/OffNote';
import { liveSheet } from '../theme/liveSheet';
// Creator Passport (features.creatorPassport, OFF; port of 0eaca4566): a card to share one's profile, Glow, Hush or both. Never looks like an ID: the card says so.
import { noGreen } from '../theme/skylineTheme';
import React, { useEffect, useState } from 'react';
import { Share, StyleSheet, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { t as $t, useConfig } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { downloadPdf } from '../lib/downloadPdf';
import { savePng } from '../lib/savePng';
import { PassportImage } from '../components/PassportImage';
import { Btn, Header, LoadState, Screen, Segmented, useToast } from '../components/UI';
import { Seals } from '../components/Seals';
import { shareMessage } from '../components/ShareProfileCard';
import { S, T } from '../theme/tokens';
import { num } from '../lib/locale';

type Variant = 'glow' | 'hush' | 'combined';
const ACCENT: Record<Variant, string> = { glow: '#C13CA8', hush: noGreen('#0E8C8C'), combined: '#5B3FD6' };
export const usePassportOn = () => useConfig(s => (s.cfg.features as any).creatorPassport === true);

export function Passport() {
  const on = usePassportOn(); const account = useSession(s => s.activeId); const { toast, show } = useToast();
  const [pick, setV] = useState<Variant>('glow'); const v: Variant = !hushShown() ? 'glow' : !glowShown() ? 'hush' : pick; const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const [n, setN] = useState(0); const [busy, setBusy] = useState(false);
  useEffect(() => { setD(null); setErr(null); if (!on || !online()) return; let live = true;
    call<any>('GET', `/me/profile-card?variant=${v}`).then(r => { if (live) setD(r); }).catch(e => { if (live) setErr(e.message); }); return () => { live = false; }; }, [v, on, account, n]);
  const kinds: Record<Variant, string> = { glow: $t("app.screens.Passport.glow", "Glow creator card"), hush: $t("app.screens.Passport.hush", "Hush card"), combined: $t("app.screens.Passport.both_card", "Hush + Glow card") };
  const words: Record<string, string> = { followers: $t("app.screens.Passport.followers", "followers"), following: $t("app.screens.Passport.following", "following"), posts: $t("app.screens.Passport.drops", "Drops") };
  const save = async () => { if (busy) return; setBusy(true); try { show(await downloadPdf(`/me/profile-card.pdf?variant=${v}`, 'loopvib-card')); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const [image, setImage] = useState(false); useEffect(() => setImage(false), [d]);
  const stats = d?.glow ? (['followers', 'following', 'posts'] as const).map(k => `${num(Number(d.glow[k]), 3)} ${words[k]}`).join('  ·  ') : '';
  const note = $t("app.screens.Passport.note", "Profile card. Not an identity document or official verification.");
  const picture = async (png: string) => { setImage(false); try { if (!png) throw new Error($t("app.screens.Passport.no_picture", "The picture couldn’t be made. Use the PDF.")); if (await savePng(png, 'loopvib-card')) show($t("app.screens.Passport.saved", "Picture ready")); } catch (e: any) { show(e.message, 'err'); } };
  return <Screen>
    <Header title={$t("app.screens.Passport.title", "Creator Passport")} sub={$t("app.screens.Passport.sub", "A card to share your profile")} />
    {!on || !online() ? <OffNote text={$t("app.screens.Passport.off", "This isn’t available right now.")} /> : <>
      {!hushShown() || !glowShown() ? null : <Segmented value={v} onChange={setV} options={[{ key: 'glow', label: 'Glow' }, { key: 'hush', label: 'Hush' }, { key: 'combined', label: $t("app.screens.Passport.both", "Both") }]} />}
      {!d ? <LoadState loading={!err} err={err} onRetry={() => setN(x => x + 1)} /> : <>
        <Ev motionKey="glow.creator_passport" kind="rise" trigger={v}><View style={[s.card, { borderTopColor: ACCENT[v] }]}>
          <Text style={s.brand}>{$t("app.screens.Passport.loopvib", "LoopVib")}</Text><Text style={s.soft}>{kinds[v]}</Text>
          <View style={s.name}><Text accessibilityRole="header" style={s.big}>{d.name}</Text><Seals of={d} side={v === 'hush' ? 'hush' : 'glow'} size={20} /></View>
          <Text style={s.soft}>{d.handle}</Text>
          {[d.tagline, d.bio, d.chatBio].filter(Boolean).map((x, i) => <Text key={i} style={s.soft}>{x}</Text>)}
          {stats ? <Text style={s.stats}>{stats}</Text> : null}
          {d.link ? <Ev motionKey="glow.passport_qr" kind="pop"><View style={s.qr} accessible accessibilityLabel={$t("app.screens.Passport.qr", "QR code of your profile link")}><QRCode value={d.link} size={120} color="#0E1838" backgroundColor="#fff" /></View></Ev> : null}
          <Text style={s.note}>{note}</Text>
        </View></Ev>
        <View style={{ gap: S.sm, marginTop: S.md }}>
          {d.link ? <Btn icon="send" title={$t("app.screens.Passport.share", "Share profile link")} onPress={() => { Share.share({ message: shareMessage(d.name, d.link) }).catch(() => {}); }} /> : <Text style={T.small}>{$t("app.screens.Passport.no_link", "Other people can’t open your profile on the web, so the card has no link or QR code.")}</Text>}
          <Btn kind="ink" disabled={busy} title={$t("app.screens.Passport.pdf", "Save as PDF")} onPress={save} />
          <Btn kind="ghost" disabled={image} title={$t("app.screens.Passport.image", "Save as picture")} onPress={() => setImage(true)} />
          {image ? <PassportImage d={d} accent={ACCENT[v]} title={kinds[v]} stats={stats} note={note} onDone={picture} /> : null}
        </View></>}</>}
    {toast}
  </Screen>;
}

const s = liveSheet(() => StyleSheet.create({
  card: { marginTop: S.md, borderRadius: 28, backgroundColor: '#0E1838', padding: vsp(22), gap: 8, borderTopWidth: 8 },
  brand: { color: '#fff', fontSize: vfs(20), fontWeight: '800' }, soft: { color: '#C9CEE0', fontSize: vfs(13), lineHeight: 19 }, name: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6, marginTop: 28 },
  big: { color: '#fff', fontSize: vfs(26), fontWeight: '800' }, stats: { color: '#fff', fontSize: vfs(14), fontWeight: '700', marginTop: 8 },
  qr: { alignSelf: 'flex-end', backgroundColor: '#fff', padding: vsp(8), borderRadius: 10 }, note: { color: '#C9CEE0', fontSize: vfs(11) },
}));
