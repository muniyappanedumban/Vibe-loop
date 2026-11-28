// Settings search + favourites (curated #027): find any setting by what it does, and pin the ones you use most.
// A plain index of real screens (no new settings are invented here); favourites live on this device only.
import React, { useEffect, useMemo, useState } from 'react';
import { View, Text } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { T, C } from '../theme/tokens';
import { Card, Row, Field } from '../components/UI';

type Entry = { id: string; t: string; d: string; route: string; params?: any; words?: string };
export const SETTINGS_INDEX: Entry[] = [
  { id: 'account', t: 'Account & security', d: 'Profile, two-factor, biometrics, sessions', route: 'Settings', params: { section: 'account' }, words: '2fa otp password login devices' },
  { id: 'privacy', t: 'Privacy & data', d: 'Visibility, export, deletion', route: 'Settings', params: { section: 'privacy' }, words: 'download my data delete account' },
  { id: 'notif', t: 'Notifications', d: 'Push categories, quiet hours', route: 'Settings', params: { section: 'notifications' }, words: 'alerts sound push' },
  { id: 'creation', t: 'Creation & costs', d: 'AI caps, render quality, language', route: 'Settings', params: { section: 'creation' } },
  { id: 'money', t: 'Monetisation', d: 'Payout minimum, currency', route: 'Settings', params: { section: 'monetisation' }, words: 'earn payout bank' },
  { id: 'audit', t: 'Audit trail', d: 'Everything you did on this device', route: 'Settings', params: { section: 'audit' } },
  { id: 'region', t: 'Region & Lingo', d: 'App language, country, zone', route: 'LanguageRegion', words: 'hindi tamil telugu language' },
  { id: 'trust', t: 'Privacy & Safety', d: 'Private account, block, restrict, Comment Guard', route: 'Trust', words: 'block restrict comments' },
  { id: 'datause', t: 'What uses your data', d: 'Optional features, device vs server', route: 'DataUse', words: 'data map privacy features' },
  { id: 'pdash', t: 'Privacy dashboard', d: 'What we hold about you, devices', route: 'PrivacyDashboard' },
  { id: 'well', t: 'Wellbeing', d: 'Daily limit, break reminders, bedtime', route: 'Wellbeing', words: 'screen time sleep' },
  { id: 'feed', t: 'Stream preferences', d: 'Interests, hidden posts, search history', route: 'FeedPrefs', words: 'not interested topics' },
  { id: 'ads', t: 'Ad preferences', d: 'Personalised ads, hide & report', route: 'AdPreferences' },
  { id: 'outbox', t: 'Outbox', d: 'Offline posts, messages & uploads', route: 'Outbox', words: 'pause upload retry' },
  { id: 'accounts', t: 'Five Faces', d: 'Switch between up to 5 @IDs', route: 'Accounts', words: 'switch account' },
  { id: 'hush', t: 'Hush settings', d: 'Everything for private chats', route: 'HushSettings' },
  { id: 'hprivacy', t: 'Hush privacy', d: 'Who can message you, last seen, receipts', route: 'HushPrivacy', words: 'read receipts online' },
  { id: 'hnotif', t: 'Hush notifications', d: 'Previews, who wrote, quiet hours, pause', route: 'HushNotifications', words: 'mute pause lock screen weekend' },
  { id: 'hchats', t: 'Hush chats', d: 'Fade timer, bubbles, font size, downloads', route: 'HushChats', words: 'disappearing text size auto download' },
  { id: 'hcalls', t: 'Hush calls', d: 'Who can ring you, data saver', route: 'HushCalls' },
  { id: 'hsec', t: 'Hush security', d: 'Encryption key, chat lock, sessions', route: 'HushSecurity', words: 'lock fingerprint e2ee' },
  { id: 'hblocked', t: 'Blocked people', d: 'People you blocked', route: 'HushBlocked' },
];
const KEY = 'vl.settings.favs';

export function SettingsFinder({ navigation }: { navigation: any }) {
  const [q, setQ] = useState(''); const [favs, setFavs] = useState<string[]>([]);
  useEffect(() => { AsyncStorage.getItem(KEY).then(v => { try { setFavs(JSON.parse(v || '[]')); } catch { /* ignore */ } }).catch(() => {}); }, []);
  const toggle = (id: string) => { const next = favs.includes(id) ? favs.filter(x => x !== id) : [...favs, id].slice(-8); setFavs(next); AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {}); };
  const hits = useMemo(() => { const w = q.trim().toLowerCase(); if (!w) return []; return SETTINGS_INDEX.filter(e => `${e.t} ${e.d} ${e.words ?? ''}`.toLowerCase().includes(w)); }, [q]);
  const fav = SETTINGS_INDEX.filter(e => favs.includes(e.id));
  const row = (e: Entry) => <Row key={e.id} icon="spark" title={e.t} sub={e.d} onPress={() => navigation.navigate(e.route, e.params)}
    right={<Text onPress={() => toggle(e.id)} accessibilityRole="button" accessibilityLabel={favs.includes(e.id) ? `Remove ${e.t} from favourites` : `Add ${e.t} to favourites`} style={{ fontSize: 20, color: favs.includes(e.id) ? C.violet : C.inkSoft, padding: 6 }}>{favs.includes(e.id) ? '★' : '☆'}</Text>} />;
  return (
    <View style={{ marginBottom: 12 }}>
      <Field placeholder="Search settings" value={q} onChangeText={setQ} accessibilityLabel="Search settings" />
      {q.trim() ? <Card>{hits.length ? hits.map(row) : <Text style={T.small}>No setting matches “{q}”.</Text>}</Card>
        : fav.length ? <Card><Text style={[T.small, { marginBottom: 4 }]}>Favourites</Text>{fav.map(row)}</Card> : null}
    </View>
  );
}
