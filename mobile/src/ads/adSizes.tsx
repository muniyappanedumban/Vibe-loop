// Ads Manager app: the ad in feed, story and reel sizes, with what is still missing (features.adsPhonePreview, OFF). Read only.
import React, { useEffect, useState } from 'react';
import { Image, ScrollView, Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Card } from '../components/CompactCard';
import { LoadState } from '../components/UI';
import { moduleCall } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { mediaUri } from '../lib/mediaUri';
import { adGaps, adLook, SIZES, type Gap, type Part } from './adSizesModel';

const call = moduleCall('ads'); const W = 132;
export function AdSizes({ c }: { c: { id: string; name?: string; type?: string; creative?: Record<string, unknown> | null } }) {
  const on = useSwitch('adsPhonePreview'); const [parts, setParts] = useState<Part[] | null>(null);
  useEffect(() => { if (!on) return; let live = true; call<{ creatives: Part[] }>('GET', `/business/campaigns/${encodeURIComponent(c.id)}/creatives`).then(r => live && setParts(r.creatives ?? []), () => live && setParts([])); return () => { live = false; }; }, [on, c.id]);   // a role that can't read the parts still sees the campaign's own ad
  if (!on) return null;
  if (!parts) return <Card><LoadState loading /></Card>;
  const l = adLook(c, parts); const gaps = adGaps(l); const pic = mediaUri(l.picture);
  const WORDS: Record<Gap, string> = { picture: $t("app.ads.adSizes.no_picture", "No picture yet. Ads with a picture are seen more."), headline: $t("app.ads.adSizes.no_headline", "No headline yet. Say in a few words what you offer."),
    link: $t("app.ads.adSizes.no_link", "No link yet. People who tap the ad have nowhere to go.") };
  const NAME = { feed: $t("app.ads.adSizes.feed", "Feed"), story: $t("app.ads.adSizes.story", "Story"), reel: $t("app.ads.adSizes.video", "Video") };
  return <Card>
    <Text style={T.h3}>{$t("app.ads.adSizes.title", "How your ad looks")}</Text>
    {l.post ? <Text style={T.small}>{$t("app.ads.adSizes.post", "Your post is shown as it is, with the Sponsored label.")}</Text> : null}
    {gaps.map(g => <Text key={g} accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 4 }]}>{WORDS[g]}</Text>)}
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingTop: S.sm }}>
      {SIZES.map(([k, ratio]) => <View key={k} accessible accessibilityLabel={$t("app.ads.adSizes.size_label", "{where} size preview").replace('{where}', NAME[k])}>
        <Text style={[T.small, { marginBottom: 4 }]}>{NAME[k]}</Text>
        <View style={{ width: W, height: W / ratio, borderRadius: R.sm, overflow: 'hidden', backgroundColor: C.track, borderWidth: 1, borderColor: C.line }}>
          {pic && !l.post ? <Image source={{ uri: pic }} style={{ position: 'absolute', width: '100%', height: '100%' }} resizeMode="cover" accessibilityIgnoresInvertColors /> : <View style={{ position: 'absolute', width: '100%', height: '100%', alignItems: 'center', justifyContent: 'center' }}><Text style={[T.small, { textAlign: 'center', padding: 6 }]}>{l.post ? $t("app.ads.adSizes.your_post", "Your post") : $t("app.ads.adSizes.your_picture", "Your picture")}</Text></View>}
          <View style={{ padding: 6, backgroundColor: 'rgba(0,0,0,0.45)' }}><Text style={{ color: '#fff', fontSize: 10, fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}>{$t("app.ads.adSizes.sponsored", "Sponsored")} · {l.brand}</Text></View>
          <View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, padding: 6, backgroundColor: 'rgba(0,0,0,0.45)', gap: 4 }}>
            {l.title ? <Text style={{ color: '#fff', fontSize: 11, fontWeight: '700' }} numberOfLines={k === 'feed' ? 2 : 3}>{l.title}</Text> : null}
            {l.cta && (l.url || l.chat) ? <Text style={{ alignSelf: 'flex-start', color: '#fff', fontSize: 10, fontWeight: '700', paddingHorizontal: 6, paddingVertical: 2, borderRadius: R.pill, backgroundColor: C.violet }}>{l.cta}</Text> : null}
          </View>
        </View>
      </View>)}
    </ScrollView>
    <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.ads.adSizes.note", "Every ad shows the Sponsored label, and people can hide or report it.")}</Text>
  </Card>;
}
