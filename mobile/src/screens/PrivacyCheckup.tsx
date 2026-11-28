// EM-14-006 "Vibe Shield" (vlq #210): a quick privacy & safety checkup. Reads the settings you already have and offers a
// one-tap fix for each; nothing new is stored. Fixes use the existing endpoints (PATCH /me/profile) or open the real screen.
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { call } from '../lib/api';

type Item = { key: string; ok: boolean; title: string; why: string; fix?: { label: string; run: () => Promise<unknown> | void } };

export function PrivacyCheckup({ navigation }: any) {
  const [items, setItems] = useState<Item[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = useCallback(async () => {
    try {
      const [p, mfa, ses] = await Promise.all([call<any>('GET', '/me/profile'), call<any>('GET', '/me/2fa').catch(() => null), call<{ items: any[] }>('GET', '/me/sessions').then(r => r.items).catch(() => null)]);
      const patch = (b: object, msg: string) => async () => { await call('PATCH', '/me/profile', b); show(msg); load(); };
      const list: Item[] = [
        { key: '2fa', ok: !!mfa?.enabled, title: 'Two-step sign-in', why: 'A code on your phone stops someone who learns your password.', fix: mfa?.available === false ? undefined : { label: 'Turn on', run: () => navigation.navigate('TwoFactor') } },
        { key: 'dm', ok: p.who_can_message !== 'everyone', title: 'Who can message you', why: p.who_can_message === 'everyone' ? 'Anyone can message you now.' : 'Only friends can message you.', fix: { label: 'Friends only', run: patch({ who_can_message: 'friends' }, 'Only friends can message you now') } },
        { key: 'private', ok: !!p.social_private, title: 'Private Glow profile', why: p.social_private ? 'Only approved followers see your Drops.' : 'Everyone can see your Drops.', fix: { label: 'Make private', run: patch({ social_private: true }, 'Your Glow profile is private') } },
        { key: 'seen', ok: p.last_seen_visible === false, title: 'Last seen', why: p.last_seen_visible === false ? 'Hidden.' : 'People can see when you were last online.', fix: { label: 'Hide', run: patch({ last_seen_visible: false }, 'Last seen hidden') } },
        ...(Array.isArray(ses) ? [{ key: 'devices', ok: ses.length <= 2, title: 'Signed-in devices', why: `${ses.length} device${ses.length === 1 ? '' : 's'} signed in. Remove any you don't recognise.`, fix: { label: 'Review', run: () => navigation.navigate('Devices') } }] : []),
      ];
      setItems(list); setErr(null);
    } catch (e: any) { setErr(e.message ?? 'Could not load your settings'); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const done = items?.filter(i => i.ok).length ?? 0;
  return (
    <Screen>
      <Header title="Privacy checkup" sub="A one-minute look at who can reach and see you" />
      {err ? <Card><Text style={T.body}>{err}</Text><Btn small title="Try again" onPress={load} style={{ marginTop: 10 }} /></Card> : !items ? <Text style={T.small}>Checking…</Text> : (<>
        <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{done} of {items.length} done</Text><Text style={T.small}>These are suggestions — choose what suits you. Nothing changes until you tap a fix.</Text></Card>
        {items.map(i => (
          <Card key={i.key} style={{ marginBottom: 10 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
              <Icon name={i.ok ? 'check' : 'shield'} size={20} color={i.ok ? C.ink : C.violet} />
              <View style={{ flex: 1 }}><Text style={{ fontWeight: '700' }}>{i.title}</Text><Text style={T.small}>{i.why}</Text></View>
              {!i.ok && i.fix ? <Btn small title={i.fix.label} onPress={() => Promise.resolve(i.fix!.run()).catch((e: any) => show(e.message, 'err'))} /> : null}
            </View>
          </Card>))}
      </>)}
      {toast}
    </Screen>
  );
}
