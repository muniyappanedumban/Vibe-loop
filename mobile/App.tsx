import { tabAlias, canonicalTab, isTab } from './src/lib/tabs';
import { LaunchSplash, splashFor } from './src/components/LaunchSplash';
import { GroupInvites } from './src/chat/screens/GroupInvites';
import React, { useEffect, useState } from 'react';
import { useBackNav } from './src/lib/backNav';
import { reduceMotion } from './src/lib/motion';
import { Platform, View, AppState, Text, Pressable } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { isDark } from './src/theme/appearance';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { NavigationContainer, createNavigationContainerRef, DefaultTheme } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { C } from './src/theme/tokens';
import { CC } from './src/chat/theme';
import { TabBar } from './src/navigation/TabBar';
import { ChatTabBar } from './src/chat/ChatTabBar';
import { useStore } from './src/store/useStore';
import { useSession, loadToken, online, useGate, APP_VERSION } from './src/lib/api';
import { useConfig as useCfgGate, versionLt } from './src/lib/config';
import { refresh } from './src/lib/sync';
import { onLeave, scope } from './src/lib/accountScope';
import { scoped } from './src/lib/screenScope';
import { afterSwitch, setCloser } from './src/lib/switching';
import { freshScreens } from './src/lib/freshScreens';
import { startUsageReporter } from './src/lib/usage';
import { useConfig, loadConfig, navItems } from './src/lib/config';
import { chat } from './src/chat/useChat';
import { gate } from './src/components/Gate';
import { ConsentGate } from './src/components/ConsentGate';
import { AnnouncementHost } from './src/components/AnnouncementHost';
import { InAppHost } from './src/components/InAppHost';
import { PromoInterstitial } from './src/components/PromoInterstitial';
import { useRoute, setNavigator } from './src/lib/guard';
import { ChatBubble } from './src/components/ModuleSwitch';
import Onboarding from './src/screens/Onboarding';
import SignIn from './src/screens/SignIn';
import { ChangeEmail, AccountRecovery } from './src/screens/Account';
import { Profile } from './src/screens/Money';
import CreatorHub from './src/screens/CreatorHub';
import { LoopsScreen, NewLoop, LoopDetail, FanReact, Archive } from './src/screens/Loops';
import { CreateHub, Copilot, Editor, Audio } from './src/screens/Create';
import { Library, Memory } from './src/screens/Library';
import { ReleaseGate, Payout } from './src/screens/Payouts';
import { EarnDashboard as Earnings } from './src/screens/Earn';
import { Features } from './src/screens/Catalog';
import { Learn } from './src/screens/LevelUp';
import { IconKitScreen } from './src/screens/IconKitScreen';
import { Live } from './src/screens/LiveLane';
import { Vault } from './src/screens/Keepers';
import { SpacesHub, WorkHub } from './src/screens/NavV2Hubs';
import { Explore } from './src/screens/Discover';
import { Notifications, Settings } from './src/screens/System';
import { SecurityCenter, TwoFactor, Devices, AccountActivity } from './src/screens/Security';
import { DeleteAccount, MyData, AccountStanding } from './src/screens/Privacy';
import { GlowExtras, HushExtras, DailySpark, Capsules, Kudos, Pacts, HushTab, SafeArrival } from './src/screens/Addons';
import { ADDON_SCREENS } from './src/screens/extras/index';
import { MenuHost } from './src/components/MenuHost';
import { AppErrorBoundary, SlowNetworkPill, UpdateNote } from './src/components/SystemStates';
import { StepUpHost } from './src/components/StepUpHost';
import { Home, Motion, Sparks, NewPost } from './src/screens/Social';
import { Search } from './src/screens/Connect';
import { PostDetail, Scheduled, EditPost } from './src/screens/PostMedia';
import { LifeReel } from './src/screens/LifeReel';
import { PayoutDetails } from './src/screens/PayoutDetails';
import { AdPreferences } from './src/screens/AdPreferences';
import { Business, BusinessCampaignNew, BusinessCampaign, BusinessBilling, BusinessLeads } from './src/screens/Business';
import { BoostCreate, Boosts, BoostDetail } from './src/screens/Boost';
import { GuardianConsent, Nominee } from './src/screens/Dpdp';
import { Emoji, Growth, Trust, SettingsHub } from './src/screens/Extras';
import { ChatList, ChatRoom, NewChat, ShareToChat, ChatSearch, Starred, LockGate } from './src/chat/screens/Chats';
import { ChatMedia } from './src/chat/screens/ChatMedia';
import { useHushPrefs } from './src/chat/hushPrefs';
import { CallScreen, CallLog, LiveCamera, SnapView, FollowRequests, needs, startParity } from './src/chat/screens/Parity';
import { GroupCall, startGroupCalls } from './src/chat/screens/GroupCall';
import { Friends, MyCode, Vibes, StatusCompose, StatusView, Towns, CreateTown, TownRoom } from './src/chat/screens/People';
import { Channels, Channel } from './src/chat/screens/Channels';
import { Stash, BackstagePass, Props, CashFlow } from './src/screens/Money2';
import { Payments, PaymentResult } from './src/screens/Payments';
import { OutboxScreen } from './src/screens/OutboxScreen';
import { EditProfile } from './src/screens/EditProfile';
import { Comments, LoveTrail, SaveStack, MoodDrop } from './src/screens/Micro';
import { ContentHub, PageView, Blog, SpeakUp, CreatorProfile, ProductView } from './src/screens/Hub';
import './src/lib/outbox';
import { ChatMe, ChangeHandle, ChatSecurity, LanguageRegion, BubbleMojiGallery, Accounts } from './src/chat/screens/Me';
import * as Hush from './src/chat/screens/HushSettings';
import { HushVault } from './src/chat/vault';
import { BlinkChain, WatchParty, Personas } from './src/screens/Chains';
import { Drafts } from './src/screens/Drafts';
import { Wellbeing, BlinkArchive, Highlights, CreatorInsights, PrivacyDashboard, Copyright, CopyrightReport } from './src/screens/Insights';
import { Nearby } from './src/screens/Nearby';
import { Orbit } from './src/screens/Orbit';
import { LeadFormFill } from './src/screens/LeadFormFill';
import { BlinkStickersEdit } from './src/components/BlinkStickers';

const Stack = createNativeStackNavigator();
const SocialTab = createBottomTabNavigator();
const ChatTab = createBottomTabNavigator();
export const navRef = createNavigationContainerRef<any>();
// Promotion Centre hosts need the current screen (never interrupt calls/sign-in/payments) and the Glow/Hush module.
const trackRoute = () => { const r = navRef.getCurrentRoute(); useRoute.setState({ name: canonicalTab(r?.name ?? null), module: useSession.getState().module === 'chat' ? 'chat' : 'social' }); };
setNavigator((route, params) => afterSwitch(() => { try { const r = tabAlias(route); if (isTab(SOCIAL_TABS, r)) (navRef as any).navigate('Main', { screen: r, params }); else if (isTab(CHAT_TABS, r)) (navRef as any).navigate('ChatMain', { screen: r, params }); else (navRef as any).navigate(route, params); } catch {} }));
useSession.subscribe(s => useRoute.setState({ module: s.module === 'chat' ? 'chat' : 'social' }));

// V2 §0.2 tab keys (Today/Spaces/Me, Inbox/Rooms/Work/VaultTab/HushMe) appear only when the server sends them (features.navV2).
const SOCIAL_TABS: Record<string, React.ComponentType<any>> = { Home, Explore, Create: NewPost, Motion, Profile, Today: Home, Spaces: SpacesHub, Me: Profile };
const CHAT_TABS: Record<string, React.ComponentType<any>> = { Chats: ChatList, Friends, Vibes, Towns, ChatMe, Inbox: ChatList, Rooms: Towns, Work: WorkHub, VaultTab: gate('HushVault', HushVault), HushMe: ChatMe };  // VaultTab: the stack already has 'Vault' (Glow saved) and 'HushVault'
/** Old tab deep links (?s=Home, vibeloop://open/Chats) land on the V2 tab that replaced them. */
// (tabAlias lives in src/lib/tabs.ts so screens can use it too)
// Stack screens: every one is wrapped by gate(key) so the server config can switch it off per country/zone/slab.
const STACK: Record<string, React.ComponentType<any>> = {
  HushSettings: needs('hushSettings', Hush.HushSettings), HushProfile: needs('hushSettings', Hush.HushProfile), HushPrivacy: needs('hushSettings', Hush.HushPrivacy), HushBlocked: needs('hushSettings', Hush.HushBlocked), HushNotifications: needs('hushSettings', Hush.HushNotifications), HushChats: needs('hushSettings', Hush.HushChats), HushArchive: needs('hushSettings', Hush.HushArchive), HushCalls: needs('hushSettings', Hush.HushCalls), HushSecurity: needs('hushSettings', Hush.HushSecurity), HushStorage: needs('hushSettings', Hush.HushStorage), HushAbout: needs('hushSettings', Hush.HushAbout), HushVault, BlinkChain, WatchParty, Personas, Drafts,
  SecurityCenter, TwoFactor, Devices, AccountActivity, DeleteAccount, MyData, AccountStanding, GlowExtras, HushExtras, DailySpark, Capsules, Kudos, Pacts, HushTab, SafeArrival, ...ADDON_SCREENS,
  Notifications, Settings, Sparks, NewPost, Search, PostDetail, Scheduled, EditPost, LifeReel, PayoutDetails, AdPreferences, Business, BusinessCampaignNew, BusinessCampaign, BusinessBilling, BusinessLeads, BoostCreate, Boosts, BoostDetail, GuardianConsent, Nominee, Emoji, Growth, Trust, SettingsHub,
  LeadFormFill: needs('leadForms', LeadFormFill), GroupInvites: needs('leadForms', GroupInvites),
  Wellbeing, BlinkArchive, Highlights, CreatorInsights, PrivacyDashboard, Copyright, CopyrightReport, Nearby, Orbit, BlinkStickersEdit,
  // Creator Studio & classic screens — restored; each can be switched off in Admin → Screen Switches.
  CreatorHub, Loops: LoopsScreen, NewLoop, LoopDetail, FanReact, Archive, CreateHub, Copilot, Editor, Audio, Library, Memory, ReleaseGate, Earnings, Payout, Features, Learn, IconKit: IconKitScreen, Live, Vault,
  Call: needs('calls', CallScreen), GroupCall: needs('groupCalls', GroupCall), CallLog: needs('calls', CallLog), LiveCamera: needs('liveCamera', LiveCamera), SnapView: needs('snaps', SnapView), FollowRequests: needs('followRequests', FollowRequests),
  ChatRoom, ChatMedia, NewChat, ShareToChat, ChatSearch, Starred, MyCode, StatusCompose, StatusView, CreateTown, TownRoom, Channels, Channel, ChangeHandle, ChatSecurity, LanguageRegion, BubbleMojiGallery, Accounts, Stash, BackstagePass, Props, CashFlow, Payments, PaymentResult, Outbox: OutboxScreen, EditProfile, Comments, LoveTrail, SaveStack, MoodDrop, ContentHub, PageView, Blog, SpeakUp, CreatorProfile, ChangeEmail, ProductView,
};
function GateOverlay() {
  const net = useGate(); const acc = useCfgGate(s => s.cfg.access);
  // Suspended: send them to Account standing (appeal + sign out) instead of a dead end
  useEffect(() => { if (net.kind === 'suspended' && navRef.isReady() && navRef.getCurrentRoute()?.name !== 'AccountStanding') navRef.reset({ index: 0, routes: [{ name: 'AccountStanding' }] }); }, [net.kind]);
  if (net.kind === 'suspended') return null;
  const g = net.kind ? net : acc?.maintenance ? { kind: 'maintenance' as const, message: acc.maintenanceMessage || 'Down for maintenance' }
    : acc?.forceUpdate && acc.minAppVersion && versionLt(APP_VERSION, acc.minAppVersion) ? { kind: 'update' as const, message: `Update required — version ${acc.minAppVersion} or newer.` } : net;
  if (!g.kind) return null;
  return (
    <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: '#120F24', alignItems: 'center', justifyContent: 'center', padding: 30 }}>
      <Text style={{ color: '#fff', fontSize: 28, fontWeight: '900', textAlign: 'center' }}>{g.kind === 'update' ? 'Update required' : g.kind === 'session' ? 'Signed out' : g.kind === 'region' ? 'Not available here' : 'Back soon'}</Text>
      <Text style={{ color: 'rgba(255,255,255,.75)', fontSize: 15, textAlign: 'center', marginTop: 12, lineHeight: 22 }}>{g.message}</Text>
      <Pressable onPress={() => { const k = g.kind; useGate.setState({ kind: null, message: '' }); if (k === 'session') { try { navRef.navigate('SignIn' as never); } catch {} } else loadConfig().catch(() => {}); }} style={{ marginTop: 24, backgroundColor: '#C8F45A', paddingHorizontal: 28, paddingVertical: 14, borderRadius: 999 }} accessibilityRole="button"><Text style={{ fontWeight: '900', color: '#0B0B12' }}>{g.kind === 'session' ? 'Sign in' : 'Try again'}</Text></Pressable>
    </View>
  );
}
export const STACK_SCREENS = Object.keys(STACK);
// Nothing an account had open stays on screen for the next one (lib/freshScreens).
const showFresh = (to: string | null, keepSignIn = true) => { if (!navRef.isReady()) return; const s = navRef.getRootState(); navRef.reset({ index: 0, routes: freshScreens(keepSignIn ? s?.routes[s.index ?? 0] as any : undefined, to, useSession.getState().module) } as any); };
onLeave(() => showFresh(scope().account)); startParity(navRef as any);
import('./src/lib/telemetry').then(m => m.startTelemetry()).catch(() => {});   // #381 aggregate telemetry: version, crash-free, module switches
startGroupCalls(navRef as any);
import('./src/lib/push').then(m => m.startPushAuto(navRef as any)).catch(() => {});   // push: auto re-register + tap-to-open
const GATED = Object.fromEntries(Object.entries(STACK).map(([k, Comp]) => [k, scoped(gate(k, Comp))]));

/** Web /app/?s=<Tab>: the tab navigators remount when config arrives (key = tab list), which dropped a deep-linked tab back to the first one. */
const deepTab = (items: { key: string }[]) => { const q0 = qs()?.get('s'); const w = q0 ? tabAlias(q0) : q0; return w && items.some(i => i.key === w) ? w : undefined; };
function SocialTabs() {
  const cfg = useConfig(s => s.cfg); const items = navItems(cfg, 'social').filter(i => SOCIAL_TABS[i.key]);
  return (
    <View style={{ flex: 1 }}>
      <SocialTab.Navigator key={items.map(i => i.key).join()} initialRouteName={deepTab(items)} tabBar={p => <TabBar {...p} />} screenOptions={{ headerShown: false, animation: reduceMotion() ? 'none' : 'shift', sceneStyle: { backgroundColor: C.bg } } as any}>
        {items.map(i => <SocialTab.Screen key={i.key} name={i.key} component={SOCIAL_TABS[i.key]} />)}
      </SocialTab.Navigator>
      {cfg.modules.chat && cfg.features.chatBubble !== false ? <ChatBubble /> : null}
    </View>
  );
}
function ChatTabs() {
  const cfg = useConfig(s => s.cfg); const items = navItems(cfg, 'chat').filter(i => CHAT_TABS[i.key]);
  useEffect(() => { chat.loadAll().catch(() => {}); const t = setInterval(() => { chat.refreshConvs().catch(() => {}); chat.pulse().catch(() => {}); }, 5000); return () => clearInterval(t); }, []);
  const lockOn = useHushPrefs(s => s.prefs.chatLock); const [unlocked, setUnlocked] = useState(false);
  useEffect(() => { useHushPrefs.getState().load(); }, []);
  if (lockOn && !unlocked) return <LockGate title="Hush" onOpen={() => setUnlocked(true)} />;  // Hush app-level chat lock
  return (
    <ChatTab.Navigator key={items.map(i => i.key).join()} initialRouteName={deepTab(items)} tabBar={p => <ChatTabBar {...p} />} screenOptions={{ headerShown: false, animation: reduceMotion() ? 'none' : 'fade', sceneStyle: { backgroundColor: CC.bg } } as any}>
      {items.map(i => <ChatTab.Screen key={i.key} name={i.key} component={CHAT_TABS[i.key]} />)}
    </ChatTab.Navigator>
  );
}

/** Everything outside the navigator that keeps what a person saw, ticked, typed or opened. Mounted anew when an account leaves. */
function Hosts() {
  const [n, setN] = useState(0); useEffect(() => onLeave(() => setN(x => x + 1)), []);
  return <Fresh key={n} />;
}
function Fresh() {
  return (
    <>
      <ConsentGate />
      <AnnouncementHost />
      <InAppHost />
      <PromoInterstitial />
      <StepUpHost />
      <MenuHost navigate={r0 => { try { const r = tabAlias(r0); (navRef as any).navigate(...(isTab(SOCIAL_TABS, r) ? ['Main', { screen: r }] : isTab(CHAT_TABS, r) ? ['ChatMain', { screen: r }] : [r])); } catch {} }} />
    </>
  );
}

/** lib/switching.closeScreens: the new screens and this counter are one commit, and React runs every cleanup of the old screens before this effect. */
function Closer() {
  const [n, setN] = useState(0); const done = React.useRef<(() => void)[]>([]);
  useEffect(() => { const d = done.current; done.current = []; d.forEach(f => f()); }, [n]);
  useEffect(() => { setCloser(how => new Promise(r => { done.current.push(r); showFresh(how === 'out' ? null : 'home', how !== 'home'); setN(x => x + 1); })); return () => setCloser(null); }, []);
  return null;
}

const SocialTabsS = scoped(SocialTabs), ChatTabsS = scoped(ChatTabs), OnboardingS = scoped(Onboarding);
const qs = () => (Platform.OS === 'web' && typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null);

/** What the start of the app waits for, read once more where it hasn't answered. */
const readAgain = () => { for (const s of [useStore, useSession, useConfig]) if (!s.persist.hasHydrated()) { try { Promise.resolve(s.persist.rehydrate()).catch(() => {}); } catch { /* next time */ } } };
export default function App() {
  const [ready, setReady] = useState(false); const [splashDone, setSplashDone] = useState(false);
  useEffect(() => { if (ready) return; const t = setInterval(readAgain, 10_000); return () => clearInterval(t); }, [ready]);
  useBackNav(navRef);  // EM-05-016 admin-configured back on the home screens
  useEffect(() => {
    const wait = (p: any) => (p.hasHydrated() ? Promise.resolve() : new Promise<void>(r => p.onFinishHydration(() => r())));
    Promise.all([wait(useStore.persist), wait(useSession.persist), wait(useConfig.persist), wait(useSession.persist).then(() => loadToken())]).then(() => {
      const space = qs()?.get('space');   // HGV2-30: /app/?space=hush|glow opens the web app in that side (website "Log in to Hush/Glow")
      if (space === 'hush' || space === 'glow') useSession.getState().setModule(space === 'hush' ? 'chat' : 'social');
      setReady(true); refresh(); loadConfig();
    });
    startUsageReporter();  // wellbeing minutes (admin switch: features.wellbeing)
    const sub = AppState.addEventListener('change', s => { if (s === 'active') { loadConfig(); refresh(); } });
    const pulse = setInterval(() => { if (online()) chat.pulse().catch(() => {}); }, 15000);
    return () => { sub.remove(); clearInterval(pulse); };
  }, []);
  const mode = useSession(s => s.mode); const module = useSession(s => s.module); const modules = useConfig(s => s.cfg.modules);
  useEffect(() => { if (ready && !splashDone) { const t = setTimeout(() => setSplashDone(true), splashFor(module) ? 1200 : 0); return () => clearTimeout(t); } }, [ready]);
  if (!ready || !splashDone) return <LaunchSplash module={module} onDone={ready ? () => setSplashDone(true) : undefined} onRetry={ready ? undefined : readAgain} />;
  const q = qs(); const rawTarget = q?.get('s'); const target = rawTarget ? tabAlias(rawTarget) : rawTarget;
  const chatRoot = module === 'chat' && modules.chat !== false && mode === 'online';
  const root = chatRoot ? 'ChatMain' : 'Main';
  const initial = target === 'Onboarding' || target === 'SignIn' ? target : !target && mode === 'none' ? 'Onboarding' : root;
  const onReady = () => {
    if (!target || target === 'Onboarding' || target === 'SignIn') return;
    const params: any = {}; q?.forEach((v, k) => { if (k !== 's' && k !== 'm') params[k] = v; });
    if (SOCIAL_TABS[target]) navRef.navigate('Main', { screen: target });
    else if (CHAT_TABS[target]) navRef.navigate('ChatMain', { screen: target });
    else navRef.navigate(target, params);
  };
  return (
    <SafeAreaProvider>
      <StatusBar style={isDark() ? "light" : "dark"} />
      <AppErrorBoundary>
      <NavigationContainer ref={navRef} onReady={() => { onReady(); trackRoute(); }} onStateChange={trackRoute} theme={{ ...DefaultTheme, colors: { ...DefaultTheme.colors, background: C.bg } }}>
        <Stack.Navigator initialRouteName={initial} screenOptions={{ headerShown: false, contentStyle: { backgroundColor: C.bg }, animation: reduceMotion() ? 'none' : 'slide_from_right' }}>
          <Stack.Screen name="Onboarding" component={OnboardingS} />
          <Stack.Screen name="SignIn" component={SignIn} />
          <Stack.Screen name="AccountRecovery" component={AccountRecovery} />
          <Stack.Screen name="Main" component={SocialTabsS} options={{ animation: 'fade' }} />
          <Stack.Screen name="ChatMain" component={ChatTabsS} options={{ animation: 'fade', contentStyle: { backgroundColor: CC.bg } }} />
          {Object.entries(GATED).map(([k, Comp]) => <Stack.Screen key={k} name={k} component={Comp} />)}
        </Stack.Navigator>
      </NavigationContainer>
      </AppErrorBoundary>
      <Hosts />
      <Closer />
      <SlowNetworkPill />
      <UpdateNote />
      <GateOverlay />
    </SafeAreaProvider>
  );
}
