// Settings search + favourites (curated #027): find any setting by what it does, and pin the ones you use most.
// A plain index of real screens (no new settings are invented here); favourites live on this device only.
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { Icon } from '../components/Icon';
import { useSkyline } from '../theme/skylineHooks';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { T, C } from '../theme/tokens';
import { Row, Field } from '../components/UI';
import { TourSpot } from '../components/Tour';
import { Card } from '../components/CompactCard';
import { build, search, searchShown, openEntry, searchKeys, type Side, type SettingEntry } from '../lib/settingsSearch';
import { useSectionsOpen } from '../lib/sectionsOpenStore';
import { tabAlias } from '../lib/tabs';
import { useConfig } from '../lib/config';
import { useStore } from '../store/useStore';
import { useSession } from '../lib/api';
/** Other words people use for the same thing (English, plus common Hindi/Tamil terms in Latin letters). */
const SYN: Record<string, string> = {
  account: 'security safety login sign in passcode', privacy: 'data gdpr dpdp erase remove', notif: 'notification bell ringtone silence dnd',
  money: 'money earnings income withdraw paisa', region: 'bhasha mozhi state rajya', trust: 'safety harassment', well: 'break rest digital wellbeing',
  hnotif: 'notification preview silence dnd', hchats: 'fade vanish font', hsec: 'security password passcode', hprivacy: 'privacy seen blue ticks typing', hcalls: 'call video voice',
};

type Entry = SettingEntry;
export const SETTINGS_INDEX: Entry[] = ([
  { id: 'account', t: 'VibeID', d: 'Profile, two-factor, biometrics, sessions', route: 'Settings', params: { section: 'account' }, words: 'account security 2fa otp password login devices' },
  { id: 'privacy', t: 'VibeShield', d: 'Visibility, export, deletion', route: 'Settings', params: { section: 'privacy' }, words: 'privacy data download my data delete account' },
  { id: 'notif', t: 'VibeNotify', d: 'Push categories, quiet hours', route: 'Settings', params: { section: 'notifications' }, words: 'notifications alerts sound push' },
  { id: 'creation', t: 'VibeFlow', d: 'AI caps, render quality, language', route: 'Settings', params: { section: 'creation' }, words: 'creation costs' },
  { id: 'money', t: 'VibeCreator', d: 'Payout minimum, currency', route: 'Settings', params: { section: 'monetisation' }, words: 'monetisation money earn payout bank' },
  { id: 'audit', t: 'VibeVault', d: 'Everything you did on this device', route: 'Settings', params: { section: 'audit' }, words: 'audit trail' },
  { id: 'region', t: 'Region & Lingo', d: 'App language and state', route: 'LanguageRegion', words: 'hindi tamil telugu language' },
  { id: 'trust', t: 'Privacy & Safety', d: 'Private account, block, restrict, Comment Guard', route: 'Trust', words: 'block restrict comments' },
  { id: 'travel', t: 'Places and travel', d: 'Place details, street view, 360°', route: 'TravelSettings', words: 'travel places map trip 360 street' },
  { id: 'datause', t: 'What uses your data', d: 'Optional features, device vs server', route: 'DataUse', words: 'data map privacy features' },
  { id: 'pdash', t: 'Privacy dashboard', d: 'What we hold about you, devices', route: 'PrivacyDashboard' },
  { id: 'elder', t: 'Elder Mode', d: 'Four big buttons, extra large words, messages read aloud', route: 'ElderMode', words: 'elder senior old parents big large easy simple buttons grandmother grandfather' },
  { id: 'well', t: 'Wellbeing', d: 'Daily limit, break reminders, bedtime', route: 'Wellbeing', words: 'screen time sleep' },
  { id: 'feed', t: 'Stream preferences', d: 'Interests, hidden posts, search history', route: 'FeedPrefs', words: 'not interested topics' },
  { id: 'algo', t: 'Your algorithm', d: 'Topics to see more or less of', route: 'MyAlgorithm', words: 'recommendations tune topics videos flicks' },
  { id: 'ads', t: 'Ad preferences', d: 'Personalised ads, hide & report', route: 'AdPreferences' },
  { id: 'adsmanager', t: 'Ads Manager', d: 'Promote your business, campaigns and leads', route: 'Business', words: 'advertise advertising promote business campaign advertiser ads vigyapan vilambaram' },
  { id: 'outbox', t: 'Outbox', d: 'Offline posts, messages & uploads', route: 'Outbox', words: 'pause upload retry' },
  { id: 'accounts', t: 'Five Faces', d: 'Switch between up to 5 @IDs', route: 'Accounts', words: 'switch account' },
  { id: 'hush', t: 'Hush settings', d: 'Everything for private chats', route: 'HushSettings' },
  { id: 'hprivacy', t: 'Hush privacy', d: 'Who can message you, last seen, receipts', route: 'HushPrivacy', words: 'read receipts online' },
  { id: 'hnotif', t: 'Hush notifications', d: 'Previews, who wrote, quiet hours, pause', route: 'HushNotifications', words: 'mute pause lock screen weekend' },
  { id: 'hchats', t: 'Hush chats', d: 'Fade timer, bubbles, font size, downloads', route: 'HushChats', words: 'disappearing text size auto download' },
  { id: 'hn-quiet', t: 'Quiet hours', d: 'Hush notifications · silence alerts at night', route: 'HushNotifications', reveal: ['HushNotifications', 'quiet-hours'], words: 'dnd do not disturb night sleep silent' },
  { id: 'hc-who', t: 'Who can call me', d: 'Hush calls · everyone, friends or nobody', route: 'HushCalls', reveal: ['HushCalls', 'who-can-call'], words: 'callers ring calls stop' },
  { id: 'hcalls', t: 'Hush calls', d: 'Who can ring you, data saver', route: 'HushCalls' },
  { id: 'invite', t: 'Invite friends', d: 'Your own invite link and code', route: 'InviteLink', words: 'invite friends refer code link share' },
  { id: 'mybuttons', t: 'My buttons', d: 'Hide buttons you never use', route: 'MyButtons', words: 'buttons hide simple clean less clutter' },
  { id: 'sound', t: 'Sound and picture', d: 'Clear voice, travel mode, volume, picture', route: 'SoundSettings', words: 'noise background headphones volume loud bass equaliser clear video quality awaaz shor' },
  { id: 'player', t: 'Player', d: 'Background play, small window, HD, videos on this phone', route: 'PlayerSettings', words: 'video movie song play background lock screen pip gallery file resume hide buttons double tap pause' },
  { id: 'hsec', t: 'Hush security', d: 'Encryption key, chat lock, sessions', route: 'HushSecurity', words: 'lock fingerprint e2ee' },
  { id: 'seccenter', t: 'Security centre', d: 'Security check-up and alerts', route: 'SecurityCenter', words: 'hacked safe checkup' },
  { id: 'twofactor', t: 'Two-step sign-in', d: 'A code as well as your password', route: 'TwoFactor', words: '2fa otp authenticator two factor' },
  { id: 'devices', t: 'Devices', d: 'Where you are signed in; sign out a device', route: 'Devices', words: 'sessions logout phone' },
  { id: 'handoff', t: 'Send to my devices', d: 'Text or a file between your phone, iPhone and computer', route: 'SendToDevices', words: 'transfer mac windows laptop computer iphone android copy paste send file' },
  { id: 'activity', t: 'Account activity', d: 'Sign-ins and changes to your account', route: 'AccountActivity', words: 'login history' },
  { id: 'delete', t: 'Delete account', d: 'Close your account for good', route: 'DeleteAccount', words: 'remove close deactivate' },
  { id: 'mydata', t: 'My data', d: 'Download a copy of your data', route: 'MyData', words: 'export download copy' },
  { id: 'handle', t: 'Change @ID', d: 'Pick a new handle', route: 'ChangeHandle', words: 'username handle rename' },
  { id: 'chatsec', t: 'Chat security', d: 'Encryption and safety in chats', route: 'ChatSecurity', words: 'encryption e2ee' },
  { id: 'notifs', t: 'Notification settings', d: 'Which alerts you get', route: 'Notifications', words: 'alerts push' },
  { id: 'hub', t: 'All settings', d: 'Every settings page', route: 'SettingsHub' },
  { id: 'hprofile', t: 'Hush profile', d: 'Name, photo and about in Hush', route: 'HushProfile' },
  { id: 'hstorage', t: 'Hush storage', d: 'Space used, clear media', route: 'HushStorage', words: 'space clear cache' },
  { id: 'harchive', t: 'Hush archive', d: 'Archived chats', route: 'HushArchive' },
  { id: 'habout', t: 'About Hush', d: 'Version and help', route: 'HushAbout', words: 'version help' },
  // Inside long screens: the hit opens the collapsible section that holds it (vibeloop1, 30 Nov).
  { id: 'ep-photos', t: 'Profile photo & cover', d: 'Edit profile · photo, cover, profile video', route: 'EditProfile', reveal: ['EditProfile', 'photos'], words: 'avatar picture dp video' },
  { id: 'ep-tagline', t: 'Tagline', d: 'Edit profile · a line under your name', route: 'EditProfile', reveal: ['EditProfile', 'tagline'], words: 'creator title' },
  { id: 'ep-bios', t: 'Bio', d: 'Edit profile · Glow and Hush bios', route: 'EditProfile', reveal: ['EditProfile', 'bios'], words: 'about description' },
  { id: 'ep-links', t: 'Profile links', d: 'Edit profile · up to 3 links', route: 'EditProfile', reveal: ['EditProfile', 'links'], words: 'website url social link' },
  { id: 'ep-state', t: 'Your state', d: 'Edit profile · for local groups and offers', route: 'EditProfile', reveal: ['EditProfile', 'state'], words: 'location region city' },
  { id: 'ep-lastseen', t: 'Last seen', d: 'Edit profile · show when you were last online', route: 'EditProfile', reveal: ['EditProfile', 'lastseen'], words: 'online status' },
  { id: 'hm-accounts', t: 'Hush accounts', d: 'Hush Me · your accounts, add another', route: 'ChatMain', tab: 'ChatMe', side: 'hush', reveal: ['ChatMe', 'accounts'], words: 'switch add account' },
  { id: 'hm-bios', t: 'Two Faces', d: 'Hush Me · a different bio per side', route: 'ChatMain', tab: 'ChatMe', side: 'hush', reveal: ['ChatMe', 'bios'], words: 'bio' },
  { id: 'hm-privacy', t: 'Privacy split', d: 'Hush Me · who can message, receipts, private profile', route: 'ChatMain', tab: 'ChatMe', side: 'hush', reveal: ['ChatMe', 'privacy'], words: 'message requests read receipts' },
  { id: 'hm-focus', t: 'Focus switch', d: 'Hush Me · mute Glow, keep Hush', route: 'ChatMain', tab: 'ChatMe', side: 'hush', reveal: ['ChatMe', 'focus'], words: 'mute quiet' },
  { id: 'sx-checkup', t: 'Privacy checkup', d: 'HushSpace · Vibe check', route: 'HushSettings', reveal: ['HushSettings', 'vibe-check'], words: 'review privacy' },
  { id: 'sx-lang', t: 'Hush language & help', d: 'HushSpace · More', route: 'HushSettings', reveal: ['HushSettings', 'more'], words: 'language region help about' },
  { id: 'hblocked', t: 'Blocked people', d: 'People you blocked', route: 'MutedAndBlocked', params: { module: 'hush' }, side: 'hush', words: 'block unblock mute hide restrict' },
] as (Omit<Entry, 'side'> & { side?: Side })[]).map(e => ({ ...e, side: e.side ?? ((e.route.startsWith('Hush') ? 'hush' : 'glow') as Side), syn: SYN[e.id] }));
const INDEX = build(SETTINGS_INDEX);      // once, in memory

export function SettingsFinder({ navigation, side = 'glow' }: { navigation: any; side?: Side }) {
  const features = useConfig(x => x.cfg.features); const sections = useConfig(x => (x.cfg as any).sections); const mine = useStore(x => x.settings) as any;
  const [q, setQ] = useState(''); const [favs, setFavs] = useState<string[]>([]); const [recent, setRecent] = useState<string[]>([]);
  const account = useSession(x => x.activeId); const { favs: KEY, recent: RECENT } = searchKeys(account);
  useEffect(() => { setFavs([]); setRecent([]); let live = true;      // a switch never shows the last account's list, even for a moment
    for (const [k, set] of [[KEY, setFavs], [RECENT, setRecent]] as const) AsyncStorage.getItem(k).then(v => { try { const x = JSON.parse(v || '[]'); if (live && Array.isArray(x)) set(x.filter((i: unknown) => typeof i === 'string')); } catch { /* ignore */ } }).catch(() => {});
    return () => { live = false; }; }, [KEY, RECENT]);
  const toggle = (id: string) => { const next = favs.includes(id) ? favs.filter(x => x !== id) : [...favs, id].slice(-8); setFavs(next); AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {}); };
  const open = (e: Entry) => { const next = [e.id, ...recent.filter(x => x !== e.id)].slice(0, 10); setRecent(next); AsyncStorage.setItem(RECENT, JSON.stringify(next)).catch(() => {}); openEntry(e, navigation, useSectionsOpen.getState().reveal, tabAlias); };
  const sky = useSkyline('glow');   // R190: the favourite mark is an icon, not a text star
  const hits = useMemo(() => search(INDEX, q, { side, features, sections, favs, recent }), [q, side, features, sections, favs, recent]);
  if (!searchShown(features, mine)) return null;
  const fav = SETTINGS_INDEX.filter(e => favs.includes(e.id) && search(INDEX, e.t, { side, features, sections }).some(h => h.e.id === e.id));
  const row = (e: Entry, other = false) => <Row key={e.id} icon="spark" title={e.t} sub={other ? `${e.side === 'hush' ? 'Hush' : 'Glow'} · ${e.d}` : e.d} onPress={() => open(e)}
    right={sky ? <Pressable onPress={() => toggle(e.id)} hitSlop={8} accessibilityRole="button" accessibilityLabel={favs.includes(e.id) ? `Remove ${e.t} from favourites` : `Add ${e.t} to favourites`} style={{ width: 40, height: 40, alignItems: 'center', justifyContent: 'center' }}><Icon name="star" size={20} color={favs.includes(e.id) ? sky.c.accent : sky.c.inkSoft} /></Pressable> : <Text onPress={() => toggle(e.id)} accessibilityRole="button" accessibilityLabel={favs.includes(e.id) ? `Remove ${e.t} from favourites` : `Add ${e.t} to favourites`} style={{ fontSize: vfs(20), color: favs.includes(e.id) ? C.violet : C.inkSoft, padding: vsp(8) }}>{favs.includes(e.id) ? '★' : '☆'}</Text>} />;
  return (
    <View style={{ marginBottom: 12 }}>
      <TourSpot id="settings.find"><Field placeholder={$t("app.screens.SettingsFinder.search_settings", "Search settings")} value={q} onChangeText={setQ} accessibilityLabel={$t("app.screens.SettingsFinder.search_settings", "Search settings")} maxLength={80} /></TourSpot>
      {q.trim() ? <Card>{hits.length ? hits.map(h => row(h.e, h.other)) : <Text style={T.small}>{$t("app.screens.SettingsFinder.no_setting_matches", "No setting matches “")}{q}”.</Text>}
        {hits.length ? null : <Row icon="bulb" title={$t('app.screens.SettingsFinder.ask_help', 'Look in Help instead')} onPress={() => navigation.navigate('ContentHub')} />}</Card>
        : fav.length ? <Card><Text style={[T.small, { marginBottom: 4 }]}>{$t("app.screens.SettingsFinder.favourites", "Favourites")}</Text>{fav.map(e => row(e))}</Card> : null}
    </View>
  );
}

/** The person's own switch (Glow and Hush share it: one setting). Hidden when the admin has switched search off. */
/** Glow settings: the switch with its words shown (a Toggle alone only tells a screen reader what it is). Nothing when the admin turned search off. */
export function SettingsSearchCard() {
  const admin = useConfig(x => x.cfg.features.settingsSearch !== false); if (!admin) return null;
  const { Card, Row } = require('../components/UI');
  return <Card><Row title={$t("app.screens.SettingsFinder.show_settings_search", "Show settings search")} right={<SettingsSearchToggle />} /></Card>;
}
export function SettingsSearchToggle({ hush = false }: { hush?: boolean }) {
  const admin = useConfig(x => x.cfg.features.settingsSearch !== false); const on = useStore(x => (x.settings as any).showSettingsSearch !== false); const set = useStore(x => x.setSetting);
  if (!admin) return null;
  const T_ = hush ? require('../chat/ui').CToggle : require('../components/UI').Toggle;
  return <T_ value={on} onChange={(v: boolean) => set('showSettingsSearch' as any, v as any)} label={$t("app.screens.SettingsFinder.show_settings_search", "Show settings search")} />;
}

/** Redesign 19 Dec (one settings place): the other settings pages, shown as links here so no panel is a dead end.
 *  Nothing moves: each page stays where it was, this only links to it. Admin switches and sections still decide what shows. */
export const OTHER_PANELS = ['hush', 'hnotif', 'notifs', 'player', 'sound', 'algo', 'travel', 'handoff'];
export function otherPanels(features: any, sections: any): Entry[] {
  return OTHER_PANELS.map(id => SETTINGS_INDEX.find(e => e.id === id)!).filter(e => e && search(INDEX, e.t, { side: e.side, features, sections }).some(h => h.e.id === e.id));
}
export function OtherSettings({ navigation }: { navigation: any }) {
  const features = useConfig(x => x.cfg.features); const sections = useConfig(x => (x.cfg as any).sections);
  const list = useMemo(() => otherPanels(features, sections), [features, sections]);
  if (!list.length) return null;
  return <Card>{list.map(e => <Row key={e.id} icon={e.side === 'hush' ? 'chat' : 'gear'} title={e.t} sub={e.d} onPress={() => openEntry(e, navigation, useSectionsOpen.getState().reveal, tabAlias)} />)}</Card>;
}
