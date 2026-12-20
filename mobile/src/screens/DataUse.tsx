// "What uses your data" (proposals P04 + P20): the optional features in this app, whether they're on for you, and
// where their data lives — only on this phone, or on LoopVib's servers. Read-only facts with links to the real
// switches; it adds no toggles of its own (roadmap rule: no fake controls).
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { T, C } from '../theme/tokens';
import { Screen, Header, Card, Row, Tag } from '../components/UI';
import { useFeature } from '../lib/config';
import { useAppLock } from '../lib/appLock';
import { call, online } from '../lib/api';

type Item = { t: string; where: 'device' | 'server' | 'both'; what: string; on: boolean | null; route?: string };
const WHERE = { device: 'Only on this phone', server: 'On LoopVib servers', both: 'Phone + servers' } as const;

export function DataUse({ navigation }: any) {
  const smart = useFeature('smartChips'); const lock = useAppLock(x => x.on);
  const [ads, setAds] = useState<boolean | null>(null); const [budget, setBudget] = useState<number | null>(null); const [favs, setFavs] = useState(false);
  useEffect(() => {
    if (online()) { call<any>('GET', '/me/ad-preferences').then(p => setAds(!!p.personalized)).catch(() => {}); call<any>('GET', '/me/push-prefs').then(p => setBudget(p.budgetPerHour ?? null)).catch(() => {}); }
    AsyncStorage.getItem('vl.settings.favs').then(v => setFavs(!!v && v !== '[]')).catch(() => {});
  }, []);
  const items: Item[] = [
    { t: 'Unsent Hush drafts', where: 'device', what: 'The text you were typing in a chat, kept for 7 days in the phone’s secure store.', on: true },
    { t: 'App lock', where: 'device', what: 'Only whether it is on and the timeout. Your fingerprint/face never leaves the phone’s own lock.', on: lock, route: 'SettingsHub' },
    { t: 'Safe link checks', where: 'device', what: 'Links are checked on this phone. We only download a list of known-bad websites.', on: true },
    { t: 'Scam safety tips', where: 'device', what: 'Message text is checked on this phone for common scam signs. Nothing is sent or reported.', on: true },
    { t: 'Smart reply chips', where: 'device', what: 'Simple rules on this phone suggest short replies. No AI service reads your chats.', on: smart },
    { t: 'Recent reactions & settings favourites', where: 'device', what: 'Your recent BubbleMoji and starred settings.', on: favs || null },
    { t: 'Personalised ads (Glow only)', where: 'server', what: 'Interests you chose. Never your messages, moods, health or other sensitive data.', on: ads, route: 'AdPreferences' },
    { t: 'Notification budget & pause', where: 'server', what: 'Your limit and pause time, so the server knows when not to send.', on: budget ? true : budget === null ? null : false, route: 'HushNotifications' },
    { t: '“Remind me” reminders', where: 'server', what: 'The reminder note and time until it’s delivered. Encrypted message text is never copied into it.', on: null },
    { t: 'Star labels & chat lists', where: 'server', what: 'Label names and which chat is in which list, so they sync to your other devices.', on: null },
  ];
  return (
    <Screen>
      <Header title={$t("app.screens.DataUse.what_uses_your_data", "What uses your data")} sub={$t("app.screens.DataUse.optional_features_and_where_their_data_l", "Optional features and where their data lives")} />
      {(['device', 'server'] as const).map(w => (
        <Card key={w} style={{ marginBottom: 12 }}>
          <Text style={T.h3} accessibilityRole="header">{WHERE[w]}</Text>
          {items.filter(i => i.where === w).map(i => <View key={i.t} style={{ paddingVertical: vsp(6) }}>
            <Row icon={w === 'device' ? 'lock' : 'globe'} title={i.t} sub={i.what} onPress={i.route ? () => navigation.navigate(i.route) : undefined}
              right={i.on === null ? undefined : <Tag label={i.on ? 'On' : 'Off'} color={i.on ? C.violet : C.inkSoft} />} />
          </View>)}
        </Card>))}
      <Text style={[T.small, { marginBottom: 20 }]}>{$t("app.screens.DataUse.hush_1_1_messages_are_end_to_end_encrypt", "Text you type in a 1:1 Hush chat can be end-to-end encrypted when both of you have keys. The words END-TO-END above a message show that it was. Our servers can read every other message, including groups, photos, files, voice notes, polls, stickers and forwarded messages. See Privacy dashboard for everything we hold about you.")}</Text>
    </Screen>
  );
}
