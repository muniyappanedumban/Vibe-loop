// #74 Ad preferences (GET/PUT /me/ad-preferences). Under-18s can't turn personalised ads on: the toggle is disabled and
// the server's explanation is shown. Hush never shows ads — said plainly here.
import { hushShown } from '../lib/sides';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState, useRef } from 'react';
import { saver } from '../lib/saver';
import { View, Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Toggle, LoadError, useToast } from '../components/UI';
import { AdsAboutCard } from '../components/AdsAbout';
import { LocationChoiceCard } from '../components/LocationConsentHost';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';

type Prefs = { personalized: boolean; canPersonalize: boolean; offered?: boolean; explain: string };
export function AdPreferences() {
  const [p, setP] = useState<Prefs | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { if (!online()) { setErr('Sign in to manage ad preferences.'); return; } setErr(null); call<Prefs>('GET', '/me/ad-preferences').then(setP).catch(e => setErr(e.message)); };
  usePulled(() => load());
  useEffect(load, []);
  const keep = useRef(saver<Prefs>({ set: setP, load: () => call('GET', '/me/ad-preferences'), fail: e => show(e.message, 'err') })).current;
  const set = (v: boolean) => { if (p?.canPersonalize) keep(() => call<Prefs>('PUT', '/me/ad-preferences', { personalized: v })); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.AdPreferences.ad_preferences", "Ad preferences")} sub={$t("app.screens.AdPreferences.sponsored_posts_in_glow", "Sponsored posts in Glow")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !p ? <SkeletonCard media={false} /> : (<>
        <Card>
          {p.offered === false ? null : <Row icon="bulb" title={$t("app.screens.AdPreferences.personalised_ads", "Personalised ads")} sub={p.canPersonalize ? (p.personalized ? 'On — matched to the interests you picked' : 'Off — ranked only by where they appear') : 'Always off for accounts under 18'}
            right={<Toggle value={p.personalized && p.canPersonalize} onChange={set} label={$t("app.screens.AdPreferences.personalised_ads", "Personalised ads")} />} />}
          <Text style={[T.small, { marginTop: 8 }]}>{p.explain}</Text>
        </Card>
        <AdsAboutCard fail={m => show(m, 'err')} />
        <View style={{ marginTop: S.md }}><LocationChoiceCard /></View>
        <Card style={{ marginTop: S.md }}>
          <Row icon="close" title={$t("app.screens.AdPreferences.hide_an_ad", "Hide an ad")} sub={$t("app.screens.AdPreferences.tap_on_any_sponsored_post_hide_this_ad", "Tap ••• on any sponsored post → Hide this ad")} />
          <Row icon="flag" title={$t("app.screens.AdPreferences.report_an_ad", "Report an ad")} sub={$t("app.screens.AdPreferences.tap_report_ad_our_team_reviews_every_rep", "Tap ••• → Report ad. Our team reviews every report.")} />
          {hushShown() ? <Row icon="lock" title={$t("app.screens.AdPreferences.ads_in_hush_stay_outside_your_chats", "Ads in Hush stay outside your chats")} sub={$t("app.screens.AdPreferences.hush_can_show_a_few_labelled_ads_in_the_", "Hush can show a few labelled ads in the chat list, between Moods and in Channels. Never inside a chat, a call, Hoods or your Vault, and never based on what you write or who you talk to.")} /> : null}
        </Card>
      </>)}
    </Screen>{toast}</View>
  );
}
