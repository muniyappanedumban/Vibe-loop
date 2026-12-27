// R95 share-profile card (features.shareProfileCard, OFF by default): your name, @handle, a QR code and the public
// profile link, with Share and Copy. Same link as Hush's ID card (lib/links profileLink), so nothing new on the server.
import { MotionArt } from '../components/MotionArt';
import React from 'react';
import { View, Text, Share } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import QRCode from 'react-native-qrcode-svg';
import { t as $t, useSwitch } from '../lib/config';
import { MyCardArt } from '../engines/MyCard';
import { profileLink } from '../lib/links';
import { Card, Btn } from './UI';
import { C, S, T } from '../theme/tokens';

export const shareMessage = (name: string, link: string) => `${name} on LoopVib: ${link}`;

/** onForward: sends your own @ID into a Hush chat (ShareToChat, type 'profile'); the button shows only where the caller can open that screen. */
export function ShareProfileCard({ name, handle, onDone, onForward }: { name: string; handle: string; onDone?: (msg: string) => void; onForward?: () => void }) {
  const link = profileLink(handle), print = useSwitch('loopPrint');      // My card (loopPrint, OFF)
  return (
    <Card style={{ alignItems: 'center', gap: S.sm, marginTop: S.md }}>
      {print ? <MyCardArt name={name} handle={handle} link={link} /> : <><Text style={T.h3}>{name}</Text>
      <Text style={T.small}>@{handle.replace(/^@/, '')}</Text></>}
      <View style={{ padding: S.sm, backgroundColor: C.white, borderRadius: 12 }}><QRCode value={link} size={160} /></View>
      <MotionArt slot="admin.card_frames" motionKey="admin.card_frames" kind="fade" style={{ width: '100%', height: 64 }} />
      <Text style={T.small} selectable>{link.replace(/^https?:\/\//, '')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        <Btn small icon="send" title={$t("app.components.ShareProfileCard.share", "Share")} onPress={() => Share.share({ message: shareMessage(name, link) }).catch(() => {})} />
        <Btn small kind="ghost" icon="copy" title={$t("app.components.ShareProfileCard.copy_link", "Copy link")} onPress={() => Clipboard.setStringAsync(link).then(() => onDone?.($t("app.components.ShareProfileCard.link_copied", "Link copied"))).catch(() => {})} />
      </View>
      {onForward ? <Btn small kind="ghost" icon="send" title={$t("app.components.ShareProfileCard.forward", "Forward in Hush")} onPress={onForward} /> : null}
    </Card>
  );
}
