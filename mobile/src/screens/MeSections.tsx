// vlq #374 Me page sections (owner screenshots, 29 Nov): instead of one long list, a few section cards that each open their
// own page. Grouping + order come from config menus.meSections (admin can rename, reorder, hide sections or move rows);
// these defaults apply until the admin sets one. Every row routes to an existing stack screen and is hidden when that
// screen/feature is switched off, so there are no dead ends. Glow and Hush share this model (module: social | chat).
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { View, Text } from 'react-native';
import { Screen, Header, Card, Row, Segmented } from '../components/UI';
import type { IconName } from '../components/Icon';
import { C, S, T } from '../theme/tokens';
import { useConfig, useStrings } from '../lib/config';
import { sectionOn } from '../lib/sectionSwitches'; import { doorOf, watchedOn } from '../lib/oneDoor';
import { withGo } from '../lib/meGo';
import { rowShown, reachableRoutes } from '../lib/meGate';
import { shownName } from '../lib/lexicon';
import { switchModule } from '../components/ModuleSwitch';
import { CollapsibleSection } from '../components/Collapsible';
import { SaveStack } from './Micro';
import { Vault } from './Keepers';
import { Watched } from '../components/DropGrid';
import { Starred } from '../chat/screens/Chats';
import { online } from '../lib/api';
import { HushLock } from '../components/HushLock';

export type MeRow = { route: string; label: string; sub?: string; icon?: IconName; needs?: string };
export type MeSectionDef = { key: string; label: string; icon: IconName; module: 'social' | 'chat'; rows: MeRow[]; enabled?: boolean; order?: number };

export const DEFAULT_SECTIONS: MeSectionDef[] = [
  { key: 'ads', label: 'Ads Manager', icon: 'chart', module: 'social', rows: [{ route: 'Business', label: 'Ads Manager', sub: 'Promote your business', icon: 'chart' }] },   // its own card, first in Library > Tools (owner: easy to find)
  { key: 'go', label: 'Shop, travel and work', icon: 'compass', module: 'social', rows: [   // owner's Me order (redesign 19 Dec): after Ads Manager; Help and Settings stay last
    { route: 'ShopStoreHome', label: 'Store', sub: 'Your own shop', icon: 'shop', needs: 'shop' },
    { route: 'ShopHome', label: 'Shopping', sub: 'Products, food and shops near you', icon: 'shop', needs: 'shop' },
    { route: 'TravelHome', label: 'Travel', sub: 'Places, trips and ways to go', icon: 'compass', needs: 'travelHome' },
    { route: 'DriverWork', label: 'Drive with LoopVib', sub: 'Your jobs, your day and your papers', icon: 'send', needs: 'shopDrivers' },
    { route: 'LiftGo', label: 'Lift', sub: 'Rides you share', icon: 'pin', needs: 'lift' },
    { route: 'WorthItCompare', label: 'Worth it', sub: 'Compare the products you saved', icon: 'bulb' },
    { route: 'Jobs', label: 'Jobs', sub: 'Openings and your applications', icon: 'archive' },
    { route: 'HomeServices', label: 'Home services', sub: 'Helpers, cooks and guides, book by the hour', icon: 'home', needs: 'shopHome' },
    { route: 'CateringHome', label: 'Food, Catering & Events', sub: 'Caterers and event planners for your functions', icon: 'gift', needs: 'catering' },
    { route: 'TravelGuide', label: 'Travel guide', sub: 'Stays, food, sights and local guides', icon: 'search', needs: 'travelGuide' },
    { route: 'MyBookings', label: 'All my bookings', sub: 'Food, tables, rides, parcels and trips', icon: 'archive', needs: 'myBookings' },
    { route: 'ShopOrders', label: 'Orders', sub: 'Follow, bills, money back', icon: 'archive', needs: 'shop' },
    { route: 'TownAsk', label: 'Ask my town', sub: 'People who live here answer', icon: 'comment', needs: 'askTown' },
    { route: 'NearNow', label: 'Right now nearby', sub: 'What your town posts now', icon: 'live', needs: 'nearNow' },
    { route: 'CartHere', label: 'Carts near me', sub: 'Sellers who are out now', icon: 'pin', needs: 'cartHere' },
    { route: 'AreaCuts', label: 'Is it only my house?', sub: 'Power, water and network in your area', icon: 'bolt', needs: 'areaCuts' },
    { route: 'StreetIssues', label: 'Street problems', sub: 'A light is out, a road is broken: tell your town', icon: 'flag', needs: 'streetIssues' },
    { route: 'TownWall', label: 'Town wall', sub: 'One big picture that your whole town makes', icon: 'palette', needs: 'townWall' }] },
  { key: 'content', label: 'Content', icon: 'bookmark', module: 'social', rows: [
    { route: 'Connections', label: 'Connections', sub: 'Friends, follows and invitations', icon: 'users', needs: 'connectionsCenter' },   // R172
    { route: 'Scheduled', label: 'Scheduled', sub: 'Posts set to go live later', icon: 'clock' },
    { route: 'Saved', label: 'Saved', sub: 'Stacks and quick-saved posts', icon: 'bookmark' },
    { route: 'LoveTrail', label: 'Love Trail', sub: 'Everything you reacted to', icon: 'heart' },
    { route: 'MyAvatar', label: 'My avatar', sub: 'A drawn you, and a 3D head', icon: 'user', needs: 'myAvatar' },
    { route: 'KolamMaker', label: 'Kolam', sub: 'A new one each time, or the one of your name', icon: 'star', needs: 'kolamMaker' },
    { route: 'BeatMaker', label: 'Beat maker', sub: 'Tap squares, make a loop, send it to a friend', icon: 'music', needs: 'beatMaker' },
    { route: 'GameMaker', label: 'Game maker', sub: 'Your own small game in one minute', icon: 'trophy', needs: 'gameMaker' },
    { route: 'LiveWall', label: 'Live wallpaper', sub: 'Your home screen follows the time of day', icon: 'image', needs: 'liveWallpaper' },
    { route: 'HandWrite', label: 'Write by hand', sub: 'Your finger writes, it becomes text', icon: 'text', needs: 'handWrite' },
    { route: 'KnowIt', label: 'Know it', sub: 'Point at a bird, a plant or a thing and read its name', icon: 'search', needs: 'knowIt' },
    { route: 'PoseCoach', label: 'Pose coach', sub: 'Counts squats and looks at your yoga pose', icon: 'motion', needs: 'poseCoach' },
    { route: 'StarMap', label: 'Star map', sub: 'Hold the phone up: these stars are there now', icon: 'star', needs: 'starMap' },
    { route: 'CalmSounds', label: 'Calm sounds', sub: 'Rain, sea or tanpura, to read or to sleep', icon: 'music', needs: 'calmSounds' },
    { route: 'StoryBook', label: 'Story book', sub: 'One question a week, in your own voice', icon: 'book', needs: 'storyBook' },
    { route: 'CapsulePair', label: 'Capsule for two', sub: 'Close a memory with a friend', icon: 'gift', needs: 'capsulePair' },
    { route: 'SkillPairs', label: 'Skill swap pairs', sub: 'Teach one thing, learn another', icon: 'bulb', needs: 'skillPairs' },
    { route: 'YourActivity', label: 'Your activity', sub: 'Your likes and comments, and take back many at once', icon: 'clock', needs: 'yourActivity' },
    { route: 'PrivateLink', label: 'Open a private link', sub: 'A Drop someone shared with you', icon: 'link', needs: 'privateShareLinks' },
    { route: 'MyLinks', label: 'My links', sub: 'Read later, short links, is a link safe', icon: 'link', needs: 'readLater|shortLinks|linkCardStyle|deadLinks|rjiLinkCheck' },
    { route: 'TravelHome', label: 'Travel', sub: 'Map, petrol, hospitals, rental and more', icon: 'compass', needs: 'travelHome' },
    { route: 'TravelList', label: 'Travel list', sub: 'Places you want to see', icon: 'pin', needs: 'travelList' },
    { route: 'CityMap', label: 'City view', sub: 'Public places on a map', icon: 'layers', needs: 'travelMap' },
    { route: 'MistMap', label: 'My map in the mist', sub: 'It clears where you have walked', icon: 'compass', needs: 'exploreFog' },
    { route: 'Trips', label: 'Trips', sub: 'Days, stops and friends', icon: 'compass', needs: 'travelTrips' },
    { route: 'TravelGuide', label: 'Area guide', sub: 'Stays, food, sights and help', icon: 'search', needs: 'travelGuide' },
    { route: 'ShopCorner', label: 'My shop corner', sub: 'Your product and your picks from other shops', icon: 'gift', needs: 'shopCreators' },
    { route: 'ShopBook', label: 'Book a visit', sub: 'Choose a store and a free time', icon: 'calendar', needs: 'shopBookings' },
    { route: 'HomeServices', label: 'Home services', sub: 'Home helpers, cooks and tour guides', icon: 'home', needs: 'shopHome' },
    { route: 'CateringHome', label: 'Food, Catering & Events', sub: 'Caterers and event planners for your functions', icon: 'gift', needs: 'catering' },
    { route: 'ShopPrint', label: 'Print and Xerox', sub: 'Send a file to a store, collect the pages', icon: 'book', needs: 'shopPrint' },
    { route: 'OneTap', label: 'One Tap', sub: 'Ask a shop: flights, hotels, grocery, gifts and more', icon: 'bolt', needs: 'oneTapFlights|oneTapHotels|oneTapGrocery|oneTapGifts|oneTapParcel|oneTapDeals' },
    { route: 'MyWork', label: 'My work', sub: 'Your days, leave and tasks with your brand', icon: 'calendar', needs: 'employees' },
    { route: 'Institutions', label: 'Colleges and training', sub: 'Join your college or training place', icon: 'book', needs: 'institutions' },
    { route: 'MyDay', label: 'My Day', sub: 'Your health notes stay on this phone', icon: 'calendar', needs: 'myDay' },
    { route: 'MoodDrop', label: 'Mood post', sub: "Today's vibe · 24h", icon: 'smile' }] },
  { key: 'create', label: 'Create', icon: 'wand', module: 'social', rows: [
    { route: 'ShopHome', label: 'VIBE STORE', sub: 'Products, food and shops near you', icon: 'shop', needs: 'shop' },
    { route: 'LiftGo', label: 'Go', sub: 'Lifts with people going your way', icon: 'pin', needs: 'lift' },
    { route: 'OwnApp', label: 'Our other apps', sub: 'Food and rides: choose what you see', icon: 'bolt', needs: 'ownApps' },
    { route: 'FamilyPeople', label: 'My family', sub: 'People who said yes, and what each one shares', icon: 'heart', needs: 'familyPeople' },
    { route: 'MyBookings', label: 'All my bookings', sub: 'Food, tables, rides, parcels and trips', icon: 'archive', needs: 'myBookings' },
    { route: 'ShopOrders', label: 'My orders', sub: 'Follow, bills, money back', icon: 'archive', needs: 'shop' },
    { route: 'MyBills', label: 'My bills', sub: 'Our apps and the shop, month by month', icon: 'cash', needs: 'ownBills' },
    { route: 'Transactions', label: 'Transactions', sub: 'Every payment with its bill', icon: 'cash', needs: 'transactions' },
    { route: 'MyMoney', label: 'My money', sub: 'What comes in and goes out, limits, bills to pay', icon: 'wallet', needs: 'moneyBook' },
    { route: 'VibeMarket', label: 'VibeMarket', sub: 'Sessions, services and things people offer', icon: 'shop', needs: 'vibeMarket' },
    { route: 'BusinessHub', label: 'Business', sub: 'Everything for your shop or service', icon: 'shop', needs: 'loopvibBusiness' },
    { route: 'GlowBusiness', label: 'Glow Business', sub: 'Your public business settings, community and plans', icon: 'shop', needs: 'glowBusiness' },
    { route: 'CreatorHub', label: 'Creator Studio', sub: 'Drafts, Video Editor, What Works & more', icon: 'wand' },
    { route: 'CrossPost', label: 'My other apps', sub: 'Post once, share everywhere', icon: 'globe', needs: 'crossPost' },
    { route: 'PostTimes', label: 'Best time to post', sub: 'When your town is here', icon: 'clock', needs: 'bestTime' },
    { route: 'ShopWords', label: 'Comment opens a chat', sub: 'Your shop answers one word', icon: 'comment', needs: 'shopWords' },
    { route: 'WaButton', label: 'My chat button', sub: 'Your link, with counts', icon: 'link', needs: 'waTaps' },
    { route: 'CreditAsks', label: 'Repost with your name', sub: 'Our accounts ask you first', icon: 'star', needs: 'creditRepost' },
    { route: 'RjiAi', label: 'RAJI', sub: 'Your assistant: chat, voice, replies and help', icon: 'spark', needs: 'rji' },   // R192: the hub had no way in (vibeloop9 device check, 13 Dec)
    { route: 'TrustedContacts', label: 'Trusted contacts', sub: 'Friends who can confirm it is you', icon: 'shield', needs: 'trustedContacts' }, { route: 'GlowNearby', label: 'Glow nearby', sub: 'Street of the day, then and now, photo walk', icon: 'compass', needs: 'glowNearby' }, { route: 'StudioExtras', label: 'Studio extras', sub: 'Old photo fix, background blur, collage, brand kit', icon: 'wand', needs: 'studioExtras' }, { route: 'LiveCamera', label: 'Lensbox', sub: 'Live camera with tints', icon: 'camera', needs: 'liveCamera' }] },
  { key: 'money', label: 'Money', icon: 'cash', module: 'social', rows: [{ route: 'CashFlow', label: 'Cash Flow', sub: 'Shop · Backstage Pass · Props', icon: 'cash', needs: 'money' }] },
  { key: 'insights', label: 'Insights', icon: 'chart', module: 'social', rows: [{ route: 'Growth', label: 'Insights', sub: 'Views, reactions & shares on your posts', icon: 'chart' }] },
  { key: 'privacy', label: 'Privacy & safety', icon: 'shield', module: 'social', rows: [
    { route: 'FollowRequests', label: 'Follow requests', sub: 'Approve followers for your private profile', icon: 'users', needs: 'followRequests' },
    { route: 'TravelSettings', label: 'Places and travel', sub: 'What you see about places, in Glow and in Hush', icon: 'compass' },
    { route: 'Trust', label: 'Privacy & Safety', sub: 'Blocks, limits, data', icon: 'shield' }] },
  { key: 'help', label: 'Help', icon: 'bulb', module: 'social', rows: [
    { route: 'ContentHub', label: 'Help & Support', sub: 'Help Hub, House Rules, Privacy Promise, SOS Lane', icon: 'bulb' },
    { route: 'Learn', label: 'Level Up', sub: 'Short lessons', icon: 'book' },
    { route: 'Handy', label: 'Handy answers', sub: 'Small answers for shop, travel, money and more', icon: 'bulb', needs: 'handy' },
    { route: 'Features', label: "What's In", sub: 'Every feature and its status (staff / testing)', icon: 'star', needs: 'trendcheck' }] },
  { key: 'settings', label: 'Settings', icon: 'gear', module: 'social', rows: [{ route: 'SettingsHub', label: 'Control Room', sub: 'Account, privacy, notifications and more', icon: 'gear' },
    { route: 'FestivalDays', label: 'Festivals', sub: 'Your state, one festival, or always the original look', icon: 'spark', needs: 'festivalLooks' },
    { route: 'PhotoColours', label: 'Colours from a photo', sub: 'Your photo gives the app its colours', icon: 'palette', needs: 'photoColours' },
    { route: 'MakeSpace', label: 'Make space', sub: 'Same photo twice, blurred photos, big videos', icon: 'trash', needs: 'spaceSaver' },
    { route: 'SoundAlert', label: 'Sound alerts', sub: 'See and feel a door bell or an alarm', icon: 'bell', needs: 'soundAlert' }] },
  // Hush Me
  { key: 'hush-chats', label: 'Chats & storage', icon: 'chat', module: 'chat', rows: [
    { route: 'BizApiPeople', label: 'Businesses that can message me', sub: 'Allow or stop each one', icon: 'users', needs: 'bizApiPeople' },
    { route: 'HushBusiness', label: 'Hush Business', sub: 'Your private business card, offers and groups', icon: 'users', needs: 'hushBusiness' },
    { route: 'NearChat', label: 'Nearby chat', sub: 'With people next to you, without internet', icon: 'live', needs: 'nearbyMesh' },
    { route: 'BizInbox', label: 'Team inbox', sub: 'Answer customers together', icon: 'chat', needs: 'bizInbox' },
    { route: 'BizChatTools', label: 'Business chat tools', sub: 'Greeting, away, replies, labels, broadcasts', icon: 'chat', needs: 'bizGreeting|bizAway|bizReplies|bizLabels|bizStats|bizBroadcast|bizCatalog|bizBooking' },
    { route: 'BizContentPlan', label: 'Content plan', sub: '12 weeks of posts: teach, prove, invite, with RAJI drafts', icon: 'calendar', needs: 'contentPlan' },
    { route: 'BizOrders', label: 'Orders and bookings', sub: 'With businesses you chat with, and from your customers', icon: 'shop', needs: 'bizCatalog|bizBooking' },
    { route: 'Starred', label: 'Star Box', sub: 'Starred messages', icon: 'star' }, { route: 'Outbox', label: 'Outbox', sub: 'Messages waiting to send', icon: 'send' },
    { route: 'MyLinks', label: 'My links', sub: 'Read later, short links, is a link safe', icon: 'link', needs: 'readLater|shortLinks|linkCardStyle|deadLinks|rjiLinkCheck' },
    { route: 'CallLog', label: 'Ring Log', sub: 'Your calls', icon: 'clock', needs: 'calls' },
    { route: 'MakeSpace', label: 'Make space', sub: 'Same photo twice, blurred photos, big videos', icon: 'trash', needs: 'spaceSaver' }] },
  { key: 'hush-privacy', label: 'Privacy & security', icon: 'shield', module: 'chat', rows: [
    { route: 'TravelSettings', label: 'Places and travel', sub: 'What you see about places, in Glow and in Hush', icon: 'compass' },
    { route: 'ChatSecurity', label: 'Lockdown', sub: 'Lock, devices, encryption', icon: 'lock' }, { route: 'ChangeHandle', label: 'New @ID', icon: 'user' }] },
  { key: 'hush-moments', label: 'Quick Looks', icon: 'camera', module: 'chat', rows: [
    { route: 'LiveCamera', label: 'Lensbox', sub: 'Camera, tints and Quick Looks', icon: 'camera', needs: 'liveCamera' }, { route: 'BubbleMojiGallery', label: 'BubbleMoji', icon: 'smile', needs: 'bubbleMojiGallery' }, { route: 'CreatorTeam', label: 'Creator team', icon: 'users', needs: 'creatorTeams' }, { route: 'ScriptTogether', label: 'Script Together', icon: 'text', needs: 'scriptTogether' }, { route: 'DropSeries', label: 'My series', icon: 'book', needs: 'dropSeries' }, { route: 'StickerStore', label: 'Sticker packs', icon: 'smile', needs: 'stickerStore' }] },
  { key: 'hush-help', label: 'Help', icon: 'bulb', module: 'chat', rows: [
    { route: 'RjiAi', label: 'RAJI', sub: 'Your assistant: chat, voice, replies and help', icon: 'spark', needs: 'rji' },
    { route: 'Handy', label: 'Handy answers', sub: 'Small answers for calls, family, home and more', icon: 'bulb', needs: 'handy' },
    { route: 'BloodHelp', label: 'Blood help', sub: 'Ask for blood, or give', icon: 'heart', needs: 'bloodHelp' },
    { route: 'ElderCare', label: 'Medicine and home', sub: 'Reminders, and I reached home', icon: 'clock', needs: 'elderCare' },
    { route: 'VoiceMode', label: 'Voice mode', sub: 'Use LoopVib without typing', icon: 'mic', needs: 'voiceMode' },
    { route: 'MathSteps', label: 'Maths in steps', sub: 'A sum, and why each step is right', icon: 'graph', needs: 'mathSteps' },
    { route: 'StudyDecks', label: 'Shared study cards', sub: 'Learn with cards that others made', icon: 'book', needs: 'deckShare' },
    { route: 'SwaraTutor', label: 'Swara tutor', sub: 'Sing, and see if each note is right', icon: 'mic', needs: 'swaraTutor' },
    { route: 'SoundAlert', label: 'Sound alerts', sub: 'See and feel a door bell or an alarm', icon: 'bell', needs: 'soundAlert' },
    { route: 'ContentHub', label: 'Help & Support', icon: 'bulb' }, { route: 'SpeakUp', label: 'Speak Up', sub: 'Report a problem', icon: 'flag' }] },
  { key: 'hush-settings', label: 'Settings', icon: 'gear', module: 'chat', rows: [
    { route: 'HushSettings', label: 'Hush Control Room', icon: 'gear', needs: 'hushSettings' }, { route: 'LanguageRegion', label: 'Region & Lingo', icon: 'globe' }, { route: 'HushExtras', label: 'Hush Extras', icon: 'spark' },
    { route: 'FestivalDays', label: 'Festivals', sub: 'Your state, one festival, or always the original look', icon: 'spark', needs: 'festivalLooks' },
    { route: 'Business', label: 'Ads Manager', sub: 'Promote your business', icon: 'chart' }] },   // shown while adsManagerApp is on (sectionSwitches: OPT_IN_ROUTES)
];

/** Sections for a module: admin config (menus.meSections) or the defaults; rows filtered by screen switches + features. */
export function useMeSections(module: 'social' | 'chat', navigation: any): MeSectionDef[] {
  const cfg = useConfig(s => s.cfg) as any; const feats = cfg.features ?? {}; const screens = cfg.screens ?? {}; const strings = useStrings();
  const names = reachableRoutes(navigation);
  const list: MeSectionDef[] = withGo(DEFAULT_SECTIONS.find(x => x.key === 'go')!, Array.isArray(cfg.menus?.meSections) && cfg.menus.meSections.length ? cfg.menus.meSections : DEFAULT_SECTIONS);
  const rowOk = (r: MeRow) => rowShown(r, feats, screens, names) && sectionOn(r.route, feats);
  return list.filter(s => s.module === module && s.enabled !== false).sort((a, b) => (a.order ?? 0) - (b.order ?? 0))
    .map(s => { const rows = s.rows.filter(rowOk); return { ...s, rows, label: strings[`me.section.${s.key}`] ?? (rows.length === 1 ? rows[0].label : s.label) }; })   // one row left ("Jobs"): the card opens that page, so it says its name, not "Shop, travel and work"
    .filter(s => s.rows.length);
}

/** The section cards on Glow Me / Hush Me. A one-row section opens its screen directly. */
export function MeSectionCards({ module, navigation, title, skip }: { module: 'social' | 'chat'; navigation: any; title?: string; /** simple mode: rows the admin places himself are not listed twice */ skip?: Set<string> }) {
  const cfg = useConfig(s => s.cfg) as any; const all = useMeSections(module, navigation); const secs = skip ? all.filter(x => !x.rows.every(r => skip.has(r.route))) : all;
  if (!secs.length) return null;  // no rows on: no cards and no empty section header
  const cards = <View style={{ marginTop: S.lg, gap: 8 }}>
    {secs.map(sec => <Card key={sec.key} style={{ paddingVertical: vsp(4) }}>
      <Row icon={sec.icon} title={sec.label} sub={sec.rows.length === 1 ? (sec.rows[0].sub ?? shownName(sec.rows[0].label)) : sec.rows.map(r => shownName(r.label)).join(' · ')} tint={C.violet}
        onPress={() => sec.rows.length === 1 ? navigation.navigate(doorOf(sec.rows[0].route, cfg)) : navigation.navigate('MeSection', { module, key: sec.key })} />
    </Card>)}
  </View>;
  if (!title) return cards;  // literal screen ids (vibeloop4's id test): one per module, so Glow and Hush keep their own open state
  return module === 'chat' ? <CollapsibleSection screen="ChatMe" id="tools" index={0} title={title}>{cards}</CollapsibleSection>
    : <CollapsibleSection screen="GlowMe" id="tools" index={0} title={title}>{cards}</CollapsibleSection>;
}

/** One section's own page. */
export function MeSection({ navigation, route }: any) {
  const module = (route?.params?.module ?? 'social') as 'social' | 'chat'; const key = route?.params?.key as string;
  const cfg = useConfig(s => s.cfg) as any; const sec = useMeSections(module, navigation).find(s => s.key === key);
  return <Screen><Header title={sec?.label ?? 'Me'} />
    {sec ? <Card>{sec.rows.map(r => <Row key={r.route + r.label} icon={r.icon} title={shownName(r.label)} sub={r.sub} onPress={() => navigation.navigate(doorOf(r.route, cfg))} />)}</Card>
      : <Text style={T.small}>{$t("app.screens.MeSections.this_section_isn_t_available", "This section isn't available.")}</Text>}
  </Screen>;
}

/** Saved + Keepers merged (owner: both were "saved Drops"): one entry with two tabs. Curated 009 (features.savedHub, OFF): starred Hush messages as a third;
 *  they come through Star Box's own rules, so a locked or vault chat is never there. */
export function Saved({ navigation, route }: any) {
  const hub = useConfig(s => (s.cfg.features as any).savedHub === true) && online() && !route?.params?.add;   // picking a stack for a Drop: no messages
  const seen = useConfig(s => watchedOn(s.cfg.features)) && online() && !route?.params?.add;
  const carry = useConfig(s => (s.cfg.features as any).continueWatching === true && (s.cfg.features as any).library !== false) && online() && !route?.params?.add;
  const [tab, setTab] = useState<'stacks' | 'quick' | 'messages' | 'watched'>(route?.params?.tab === 'watched' ? 'watched' : 'stacks');
  const tabs = <Segmented style={{ marginBottom: S.md }} options={[{ key: 'stacks', label: 'Stacks' }, { key: 'quick', label: 'Quick saves' }, ...(hub ? [{ key: 'messages', label: $t("app.screens.MeSections.messages", "Messages") }] : []), ...(seen || carry ? [{ key: 'watched', label: $t("app.components.DropGrid.watched", "Watched") }] : [])]} value={tab} onChange={setTab as any} />;
  if (tab === 'messages' && hub) return <HushLock><Starred navigation={navigation} topSlot={tabs} /></HushLock>;
  if (tab === 'watched' && (seen || carry)) return <Watched navigation={navigation} topSlot={tabs} seen={seen} carry={carry} />;
  return tab !== 'quick' ? <SaveStack navigation={navigation} route={route} topSlot={tabs} /> : <Vault navigation={navigation} topSlot={tabs} />;
}
export { switchModule };
