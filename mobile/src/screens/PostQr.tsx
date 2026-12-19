// Owner 12 Dec (d): a post's own share page — its QR code and link (copy, or share outside). Anyone who scans the code with the
// in-app scanner (Scan to join, which reads post links while postQr is ON) opens the post inside the app; saving or downloading it
// then follows the post's own rules (SaveMedia: features.mediaDownloads, the owner's download setting and watermark). features.postQr (OFF).
import { vsp } from '../theme/tokens';
import React from 'react';
import { liveSheet } from '../theme/liveSheet';
import { StyleSheet, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import * as Clipboard from 'expo-clipboard';
import { t as $t } from '../lib/config';
import { postLink } from '../lib/links';
import { Btn, Header, Screen, useToast } from '../components/UI';
import { shareOutside } from './Micro';
import { S, T } from '../theme/tokens';

export function PostQr({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const text = String(route?.params?.text ?? '');
  const { show, toast } = useToast(); const url = id ? postLink(id) : '';
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t('app.screens.PostQr.title', 'Share this post')} sub={$t('app.screens.PostQr.sub', 'Scan the code in LoopVib to open it')} />
      {url ? <View style={s.qr} accessible accessibilityLabel={$t('app.screens.PostQr.qr', 'QR code of the post link')}><QRCode value={url} size={200} color="#0E1838" backgroundColor="#FFFFFF" /></View> : null}
      <Text selectable style={[T.small, s.link]} numberOfLines={2}>{url}</Text>
      <Btn title={$t('app.screens.PostQr.copy', 'Copy link')} icon="link" onPress={() => Clipboard.setStringAsync(url).then(() => show($t('app.screens.PostQr.copied', 'Link copied')))} />
      <View style={{ height: S.sm }} />
      <Btn kind="ghost" title={$t('app.screens.PostQr.share', 'Share outside the app')} icon="send" onPress={() => shareOutside({ id, text })} />
      <View style={{ height: S.sm }} />
      <Btn kind="ghost" title={$t('app.screens.PostQr.scan', 'Scan a code')} icon="camera" onPress={() => navigation.navigate('QrJoin')} />
    </Screen>{toast}</View>
  );
}

const s = liveSheet(() => StyleSheet.create({
  qr: { alignSelf: 'center', padding: vsp(16), backgroundColor: '#FFFFFF', borderRadius: 20, marginVertical: S.lg },
  link: { textAlign: 'center', marginBottom: S.md },
}));
