// #74 Ad preferences (GET/PUT /me/ad-preferences). Under-18s can't turn personalised ads on: the toggle is disabled and
// the server's explanation is shown. Hush never shows ads — said plainly here.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Toggle, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { useRefreshable } from '../lib/refreshScope';

type Prefs = { personalized: boolean; canPersonalize: boolean; explain: string };
export function AdPreferences() {
  const [p, setP] = useState<Prefs | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const fetchData = () => call<Prefs>('GET', '/me/ad-preferences').then(setP);
  useRefreshable(() => fetchData().then(() => setErr(null)), p != null);
  const load = () => { if (!online()) { setErr('Sign in to manage ad preferences.'); return; } setErr(null); fetchData().catch(e => setErr(e.message)); };
  useEffect(load, []);
  const set = (v: boolean) => { if (!p || !p.canPersonalize) return; setP({ ...p, personalized: v });
    call<Prefs>('PUT', '/me/ad-preferences', { personalized: v }).then(setP).catch(e => { setP(p); show(e.message, 'err'); }); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Ad preferences" sub="Sponsored posts in Glow" />
      {err ? <LoadError msg={err} onRetry={load} /> : !p ? <SkeletonCard media={false} /> : (<>
        <Card>
          <Row icon="bulb" title="Personalised ads" sub={p.canPersonalize ? (p.personalized ? 'On — matched to the interests you picked' : 'Off — ranked only by where they appear') : 'Always off for accounts under 18'}
            right={<Toggle value={p.personalized && p.canPersonalize} onChange={set} label="Personalised ads" />} />
          <Text style={[T.small, { marginTop: 8 }]}>{p.explain}</Text>
        </Card>
        <Card style={{ marginTop: S.md }}>
          <Row icon="close" title="Hide an ad" sub="Tap ••• on any sponsored post → Hide this ad" />
          <Row icon="flag" title="Report an ad" sub="Tap ••• → Report ad. Our team reviews every report." />
          <Row icon="lock" title="Ads in Hush stay outside your chats" sub="Hush can show a few labelled ads in the chat list, between Moods and in Channels. Never inside a chat, a call, Hoods or your Vault, and never based on what you write or who you talk to." />
        </Card>
      </>)}
    </Screen>{toast}</View>
  );
}
