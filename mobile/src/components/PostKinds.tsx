// EM-13-008 Question posts / EM-13-009 Link posts: how they look in the feed. Links are never fetched by the server;
// we show the domain and open the page outside LoopVib after a clear label.
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { t as $t, feature, useSwitch } from '../lib/config';
import { openInApp } from '../lib/linkSheet';
import React from 'react';
import { View, Text, Pressable, Linking } from 'react-native';
import { C, T } from '../theme/tokens';
import { Icon } from './Icon';
import { shopPrice, useShopPrice } from './LinkCard';
import { inkOn } from '../lib/contrast';
import { ShopPrice } from './FoundParts';

export function QuestionCard({ p, onAnswer }: { p: any; onAnswer?: () => void }) {
  return (
    <View style={{ backgroundColor: p.bg ?? C.violet, borderRadius: 22, padding: vsp(20), minHeight: 180, justifyContent: 'center' }}>
      <Text style={{ color: inkOn(p.bg ?? C.violet), fontWeight: '800', fontSize: vfs(12), letterSpacing: 1 }}>{$t("app.components.PostKinds.question", "QUESTION")}</Text>
      <Text style={{ color: inkOn(p.bg ?? C.violet), fontWeight: '800', fontSize: vfs(22), marginVertical: 10 }}>{p.text}</Text>
      <Pressable hitSlop={{ top: 5, bottom: 5, left: 12, right: 12 }} onPress={onAnswer} accessibilityRole="button" accessibilityLabel={$t("app.components.PostKinds.answer_this_question", "Answer this question")} style={{ alignSelf: 'flex-start', backgroundColor: '#fff', borderRadius: 16, paddingHorizontal: vsp(14), paddingVertical: vsp(8) }}>
        <Text style={{ color: linkInk(), fontWeight: '800' }}>{$t("app.components.PostKinds.answer", "Answer")}{p.commentCount ? ` · ${p.commentCount}` : ''}</Text>
      </Pressable>
    </View>
  );
}

export function LinkCard({ p }: { p: any }) {
  const l = p.canvas?.link; const item = useShopPrice(l?.url); if (!l?.url) return null;
  return (
    <View>
      {p.text ? <Text style={[T.body, { marginBottom: 8 }]}>{p.text}</Text> : null}
      <Pressable onPress={() => { if (!openInApp(l.url, feature('inAppBrowser'))) Linking.openURL(l.url); }} accessibilityRole="link" accessibilityLabel={item ? `${item.title}, ${shopPrice(item)}` : `Open ${l.domain} outside LoopVib`}
        style={{ flexDirection: 'row', alignItems: 'center', gap: 12, borderWidth: 1, borderColor: C.line, borderRadius: 16, padding: vsp(14) }}>
        <Icon name="link" size={22} color={C.violet} />
        <View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{item?.title ?? l.domain}</Text><Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{item ? shopPrice(item) : l.url}</Text></View>
        <Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t("app.components.PostKinds.opens_outside", "Opens outside")}</Text>
      </Pressable>
      <ShopPrice url={l.url} />
    </View>
  );
}

/** Owner 21 Dec (next phase, features.postLinks): the website a creator added to a photo, video or post. */
export function LinkBar({ p }: { p: any }) {
  const l = p.canvas?.link; const on = useSwitch('postLinks'); if (!on || !l?.url || p.kind === 'link') return null;
  return <Pressable onPress={() => { if (!openInApp(l.url, feature('inAppBrowser'))) Linking.openURL(l.url); }} accessibilityRole="link" accessibilityLabel={`${$t("app.components.PostKinds.open_site", "Open website")} ${l.domain}`}
    style={{ flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 44, paddingHorizontal: 12, borderRadius: 12, backgroundColor: C.surface, marginTop: 8 }}>
    <Icon name="link" size={18} color={C.violet} /><Text style={[T.small, { flex: 1, fontWeight: '700' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{l.domain}</Text>
    <Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t("app.components.PostKinds.open_site", "Open website")}</Text>
  </Pressable>;
}
