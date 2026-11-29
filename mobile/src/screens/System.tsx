import { Fx, useMotion } from '../lib/motion';
import { AppIconPicker } from '../components/AppIconPicker';
import { useLiveSync } from '../lib/sync';
import React, { useEffect, useState } from 'react';
import { MadeBy } from '../components/MadeBy';
import { View, Text, Pressable, Linking } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Chip, Row, Toggle, Section, Btn, useToast, Tag } from '../components/UI';
import { Icon } from '../components/Icon';
import { useStore } from '../store/useStore';
import { useUploadQuality, UPLOAD_QUALITY, QUALITY_NOTE } from '../lib/uploadQuality';
import { ago } from '../lib/util';
import { online, useSession, call } from '../lib/api';
import { bg, signOut, refresh } from '../lib/sync';
import { useSocial } from '../store/useSocial';
import { switchModule, ROUTE_ALIAS } from '../components/ModuleSwitch';

const REMOVED = new Set(['Tribes']);  // only routes that no longer exist; restored screens navigate normally
// A function, not a constant: C's colours change when the Dark appearance is applied after this module loads.
const KIND_OF = (): Record<string, { icon: any; tint: string }> => ({ comment: { icon: 'comment', tint: C.violet }, like: { icon: 'heart', tint: C.lime }, follow: { icon: 'users', tint: C.violet }, follow_request: { icon: 'users', tint: C.tangerine }, follow_accepted: { icon: 'check', tint: '#14B88D' }, mention: { icon: 'hash', tint: C.violet }, friend: { icon: 'users', tint: '#14B88D' }, ping: { icon: 'heart', tint: C.pink }, dm: { icon: 'chat', tint: '#14B88D' }, town: { icon: 'users', tint: C.tangerine }, reaction: { icon: 'smile', tint: C.lime }, approval: { icon: 'fingerprint', tint: C.pink }, earning: { icon: 'cash', tint: '#0D795C' }, system: { icon: 'flag', tint: C.tangerine }, loop: { icon: 'loops', tint: C.violet } });
const KIND = new Proxy({} as Record<string, { icon: any; tint: string }>, { get: (_, k: string) => KIND_OF()[k] });
export function Notifications({ navigation }: any) {
  useLiveSync();
  const st = useStore(); const soc = useSocial();
  const moNew = useMotion('both.new_notice'); const moSweep = useMotion('both.mark_all_read'); const moDone = useMotion('both.notice_action_done');
  const [sweep, setSweep] = useState(0); const [done, setDone] = useState(0);
  const tick = () => { setDone(x => x + 1); setTimeout(() => setDone(0), 1200); };
  const [f, setF] = useState('all'); const [older, setOlder] = useState<any[]>([]); const [more, setMore] = useState<boolean>(st.notices.length >= 100); const { toast, show } = useToast();
  const all = [...st.notices, ...older.filter(o => !st.notices.some(n => n.id === o.id))];
  const list = all.filter(n => f === 'all' || (f === 'unread' ? !n.read : n.kind === f));
  // both.grouped_stack: 3+ pings of the same kind in a row collapse into one stack; tap to expand.
  const moStack = useMotion('both.grouped_stack'); const [openG, setOpenG] = useState<Record<string, boolean>>({});
  const groups: typeof list[] = []; for (const n of list) { const g = groups[groups.length - 1]; if (g && g[0].kind === n.kind && g[0].title === n.title) g.push(n); else groups.push([n]); }
  const remove = (id: string) => { if (online()) call('DELETE', `/notices/${id}`).catch(() => {}); useStore.setState(s => ({ notices: s.notices.filter(n => n.id !== id) }) as any); setOlder(o => o.filter(n => n.id !== id)); };
  const clearRead = () => { if (online()) call('DELETE', '/notices').then(() => { show('Cleared read pings'); tick(); }).catch(e => show(e.message, 'err')); useStore.setState(s => ({ notices: s.notices.filter(n => !n.read) }) as any); setOlder(o => o.filter(n => !n.read)); };
  const loadOlder = () => { const last = all[all.length - 1]; if (!last) return; call<any>('GET', `/notices?before=${last.at}&limit=30`).then(r => { setOlder(o => [...o, ...r.items]); setMore(!!r.nextBefore); }).catch(e => show(e.message, 'err')); };
  return (
    <Screen onRefresh={() => import('../lib/sync').then(m => m.pullSync())}>
      <Header title="Pings" sub={`${st.notices.filter(n => !n.read).length} unread`} right={<View style={{ flexDirection: 'row', alignItems: 'center', gap: 16 }}><Pressable onPress={() => { st.readAll(); setSweep(x => x + 1); }} accessibilityRole="button" accessibilityLabel="Mark all read" hitSlop={10} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: C.violet, fontWeight: '700' }}>Mark all read</Text></Pressable><Pressable onPress={clearRead} accessibilityRole="button" accessibilityLabel="Clear read pings" hitSlop={10} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: C.inkSoft, fontWeight: '700' }}>Clear read</Text></Pressable></View>} />
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: S.lg }}>{['all', 'unread', 'reaction', 'approval', 'earning', 'system'].map(k => <Chip key={k} label={k[0].toUpperCase() + k.slice(1)} active={f === k} onPress={() => setF(k)} />)}</View>
      {done ? <Fx on={moDone} kind="stamp" trigger={done} style={{ alignSelf: 'center', marginBottom: 8 }}><Icon name="check" size={22} color={C.mint} /></Fx> : null}
      <Fx on={moSweep && sweep > 0} kind="shimmer" trigger={sweep}>
      {groups.map(g => g.length >= 3 && !openG[g[0].id] ? (
        <Fx key={'g' + g[0].id} on={moStack} kind="pop" trigger={g.length}><Pressable onPress={() => setOpenG(o => ({ ...o, [g[0].id]: true }))} accessibilityRole="button" accessibilityLabel={`${g.length} ${g[0].kind} pings, tap to expand`} style={{ marginBottom: 14 }}>
          <View style={{ position: 'absolute', left: 12, right: 12, top: 8, height: '100%', borderRadius: 18, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, opacity: 0.6 }} />
          <Card style={{ padding: 6, paddingHorizontal: 12, borderColor: g.some(n => !n.read) ? C.violet : C.line }}><Row icon={(KIND[g[0].kind] ?? KIND.system).icon} tint={(KIND[g[0].kind] ?? KIND.system).tint} title={`${g.length} ${g[0].kind === 'reaction' ? 'reactions' : 'pings'}`} sub={`${g[0].title} and ${g.length - 1} more · ${ago(g[0].at)}`} /></Card>
        </Pressable></Fx>
      ) : g.map(n => (
        <Fx key={n.id} on={moNew && !n.read} kind="drop"><Card style={{ marginBottom: 10, padding: 6, paddingHorizontal: 12, borderColor: n.read ? C.line : C.violet }} onPress={() => { st.readNotice(n.id); const m = (n as any).module; if (m === 'chat') switchModule(navigation, 'chat', n.route ? { screen: n.route, params: n.params } : undefined); else if (n.route && !REMOVED.has(n.route)) { const r = n.route === 'Profile' && (n.params as any)?.id ? 'CreatorProfile' : ROUTE_ALIAS[n.route] ?? n.route; if (['Home', 'Explore', 'Create', 'Motion', 'Profile'].includes(r)) navigation.navigate('Main', { screen: r, params: n.params }); else navigation.navigate(r, n.params); } }}>
          <Row icon={(KIND[n.kind] ?? KIND.system).icon} tint={(KIND[n.kind] ?? KIND.system).tint} title={n.title} sub={`${(n as any).module === 'chat' ? 'Chat · ' : ''}${n.body} · ${ago(n.at)}`} right={<View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>{n.kind === 'follow' && (n.params as any)?.id && !soc.following.includes((n.params as any).id) && !soc.requested.includes((n.params as any).id) ? <Pressable onPress={() => { soc.follow((n.params as any).id); st.readNotice(n.id); }} hitSlop={8} accessibilityRole="button" accessibilityLabel="Follow back" style={{ backgroundColor: C.violet, borderRadius: 14, paddingHorizontal: 12, paddingVertical: 6 }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>Follow back</Text></Pressable> : null}{!n.read ? <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: C.pink }} /> : null}<Pressable accessibilityRole="button" onPress={() => remove(n.id)} hitSlop={10} accessibilityLabel="Delete ping"><Icon name="close" size={16} color={C.inkSoft} /></Pressable></View>} />
        </Card></Fx>
      )))}
      </Fx>
      {more && online() ? <Btn small kind="ghost" title="Load older pings" onPress={loadOlder} /> : null}
      {!list.length ? <Text style={T.small}>No pings here.</Text> : null}
    {toast}</Screen>
  );
}

/** Push categories for this account (server: /me/push-prefs) — the old device-only toggles were removed (they did nothing). */
const PUSH_CATS: [string, any, string, string][] = [
  ['messages', 'chat', 'Messages', 'Hush chats, groups, Hoods'], ['calls', 'live', 'Calls', 'Incoming voice, face and group calls'],
  ['social', 'heart', 'Glow activity', 'Glows, comments, reactions, follows, mentions'], ['money', 'cash', 'Money', 'Props, orders, payouts'],
  ['location', 'pin', 'Location', 'Safe arrival and place alerts'], ['account', 'shield', 'Account & security', 'Sign-ins, security and standing']];
export function PushPrefsCard() {
  const moBell = useMotion('both.notifications_toggle'); const [ring, setRing] = useState<string | null>(null);
  const [p, setP] = useState<{ categories: Record<string, boolean>; devices: number } | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (online()) call<any>('GET', '/me/push-prefs').then(setP).catch(e => setErr(e.status === 404 ? 'Push settings arrive with the next server update.' : e.message)); }, []);
  const set = (k: string, v: boolean) => { if (!p) return; setRing(k + v); setP({ ...p, categories: { ...p.categories, [k]: v } }); call<any>('PUT', '/me/push-prefs', { [k]: v }).then(setP).catch(() => setP(p)); };
  if (!online()) return <Card><Text style={T.small}>Sign in to choose which push notifications you get.</Text></Card>;
  if (err) return <Card><Text style={T.small}>{err}</Text></Card>;
  if (!p) return <Card><Text style={T.small}>Loading…</Text></Card>;
  return (
    <Card>
      {PUSH_CATS.map(([k, icon, t, sub]) => <Row key={k} icon={icon} title={t} sub={sub} right={<Fx on={moBell && !!ring?.startsWith(k)} kind="wobble" trigger={ring}><Toggle value={p.categories[k] !== false} onChange={v => set(k, v)} label={t} /></Fx>} />)}
      <Text style={[T.small, { marginTop: 8 }]}>{p.devices ? `Sent to ${p.devices} device${p.devices === 1 ? '' : 's'} signed in to this account.` : 'No device has push turned on yet — allow notifications when the app asks.'}</Text>
    </Card>
  );
}
/** Search engines (public site, opt-in): /me/seo. Teens and private/hidden profiles can't be listed. */
function SeoCard() {
  const [d, setD] = useState<{ indexProfile: boolean; canIndex: boolean; why: string | null } | null>(null); const handle = useSession(x => x.accounts.find(a => a.id === x.activeId)?.handle ?? '');
  const base = useSession(x => x.apiUrl);
  useEffect(() => { if (online()) call<any>('GET', '/me/seo').then(setD).catch(() => setD(null)); }, []);
  if (!d) return null;
  const toggle = (v: boolean) => { setD({ ...d, indexProfile: v }); call<any>('PUT', '/me/seo', { indexProfile: v }).then(setD).catch(() => setD(d)); };
  return (
    <Card style={{ marginBottom: 12 }}>
      <Row icon="globe" title="Show my profile in search engines" sub={d.canIndex ? (d.indexProfile ? 'Google and AI search can show your public profile' : 'Off — your profile stays out of search engines') : (d.why ?? 'Not available for this account')}
        right={<Toggle value={d.indexProfile && d.canIndex} onChange={v => d.canIndex && toggle(v)} label="Show my profile in search engines" />} />
      {handle ? <Row icon="link" title="View my public page" sub="What people see on the web" onPress={() => Linking.openURL(`${base}/_site/@${handle.replace(/^@/, '')}`).catch(() => {})} /> : null}
    </Card>
  );
}
export function Settings({ route, navigation }: any) {
  const sec: string | undefined = route?.params?.section; const show_ = (k: string) => !sec || sec === k;
  const st = useStore(); const s = st.settings; const set = st.setSetting; const uq = useUploadQuality();
  const { toast, show } = useToast();
  const exportData = () => {
    const data = JSON.stringify(useStore.getState(), null, 2);
    if (typeof document !== 'undefined') { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([data], { type: 'application/json' })); a.download = 'vibeloop-my-data.json'; a.click(); }
    show('Your data export is ready');
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen onRefresh={() => import('../lib/sync').then(m => m.pullSync())}>
        <Header title={sec ? ({ account: "Account & security", privacy: "Privacy & data", notifications: "Notifications", creation: "Creation & costs", monetisation: "Monetisation", audit: "Audit trail" } as any)[sec] : "Control Room"} sub={sec ? "Control Room" : undefined} />
        {show_('account') ? <Section title="Account & security">
          <Card>
            <Row icon="user" title={st.user.name} sub={st.user.handle} />
            <Row icon="shield" title="Security centre" sub="Sign-ins, devices, alerts and a security checkup" onPress={() => navigation.navigate('SecurityCenter')} />
            <Row icon="lock" title="Two-factor sign-in" sub="Authenticator app + recovery codes" onPress={() => navigation.navigate('TwoFactor')} />
            <Row icon="fingerprint" title="Biometric for publish & payout" right={<Toggle value={s.biometric} onChange={v => set('biometric', v)} label="Biometric" />} />
            <Row icon="layers" title="Your devices" sub="Where you're signed in" onPress={() => navigation.navigate('Devices')} />
            <Row icon="clock" title="Account activity" sub="Sign-ins and security changes" onPress={() => navigation.navigate('AccountActivity')} />
            <Row icon="flag" title="Account standing" sub="Removed content, limits, appeals" onPress={() => navigation.navigate('AccountStanding')} />
            <Row icon="download" title="Download my data" onPress={() => navigation.navigate('MyData')} />
            <Row icon="close" tint={C.danger} title="Delete account" onPress={() => navigation.navigate('DeleteAccount')} />
          </Card>
        </Section> : null}
        {show_('privacy') ? <Section title="Privacy & data">
          <SeoCard />
          <Card style={{ marginBottom: 12 }}>
            <Row icon="shield" title="Guardian consent" sub="For accounts under 18" onPress={() => navigation.navigate('GuardianConsent')} />
            <Row icon="user" title="Nominee" sub="Someone who can act on your data if you can't" onPress={() => navigation.navigate('Nominee')} />
          </Card>
          <Card>
            <Row icon="eye" title="Muted & blocked" sub="Accounts, words and posts you've muted, hidden, restricted or blocked" onPress={() => navigation.navigate('MutedAndBlocked')} />
            <Text style={[T.tiny, { marginTop: 4 }]}>WHO CAN JOIN LOOPS</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10 }}>{(['invite', 'request', 'anyone'] as const).map(v => <Chip key={v} label={v === 'invite' ? 'Invite only' : v === 'request' ? 'Request' : 'Anyone'} active={s.whoCanJoin === v} onPress={() => set('whoCanJoin', v)} />)}</View>
            <Text style={T.tiny}>DEFAULT VISIBILITY</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10 }}>{(['public', 'unlisted', 'supporters'] as const).map(v => <Chip key={v} label={v} active={s.defaultVisibility === v} onPress={() => set('defaultVisibility', v)} />)}</View>
            <Row icon="download" title="Download my data" onPress={exportData} />
            <Row icon="check" title="Consent records" sub="Terms v1 · Loop reactions research: off" />
            <Row icon="clock" title="Retention preference" sub="Keep deleted drafts 30 days" />
            <Row icon="trash" title="Request account deletion" tint={C.danger} onPress={() => { st.log('privacy.deletion_request', st.user.handle); bg('POST', '/privacy/deletion'); show(online() ? 'Deletion request sent to the VibeLoop team' : 'Offline demo: request logged on this device only'); }} />
          </Card>
        </Section> : null}
        {show_('notifications') ? <Section title="Push notifications">
          <PushPrefsCard />
        </Section> : null}
        {show_('account') ? <AppIconPicker /> : null}
        {show_('creation') ? <Section title="Creation & costs">
          <Card>
            <Row icon="spark" title="AI features" sub={`Monthly cap ₹${s.aiMonthlyCap} · not enforced yet`} right={<Toggle value={s.aiEnabled} onChange={v => set('aiEnabled', v)} label="AI features" />} />
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 8 }}>{[250, 500, 1000].map(v => <Chip key={v} label={`₹${v}`} active={s.aiMonthlyCap === v} onPress={() => set('aiMonthlyCap', v)} />)}</View>
            <Text style={T.tiny}>RENDER QUALITY</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10 }}>{(['720p', '1080p', '4K'] as const).map(v => <Chip key={v} label={v === '4K' ? '4K · not available yet' : v} active={s.renderQuality === v} onPress={() => set('renderQuality', v)} />)}</View>
            {s.renderQuality === '4K' ? <Text style={[T.small, { marginBottom: 8 }]}>4K isn’t available yet — videos are rendered to at most 1280 px tall for now.</Text> : null}
            <Text style={T.tiny}>UPLOAD QUALITY</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10, flexWrap: 'wrap' }}>{UPLOAD_QUALITY.map(o => <Chip key={o.key} label={o.label} active={uq.q === o.key} onPress={() => uq.set(o.key)} />)}</View>
            <Text style={[T.small, { marginBottom: 10 }]}>{UPLOAD_QUALITY.find(o => o.key === uq.q)?.sub}. {QUALITY_NOTE}</Text>
            <Text style={T.tiny}>LANGUAGE MODE</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10, flexWrap: 'wrap' }}>{['Hinglish', 'English', 'Tamil', 'Marathi', 'Bengali'].map(v => <Chip key={v} label={v} active={s.language === v} onPress={() => set('language', v)} />)}</View>
            <Text style={T.tiny}>AUTO-SAVE INTERVAL</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10 }}>{[5, 15, 60].map(v => <Chip key={v} label={`${v}s`} active={s.autosaveSec === v} onPress={() => set('autosaveSec', v)} />)}</View>
            <Row icon="download" title="Export location" sub="Device · VibeLoop/Exports" />
          </Card>
        </Section> : null}
        {show_('monetisation') ? <Section title="Monetisation">
          <Card>
            <Text style={T.tiny}>MINIMUM PAYOUT</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10 }}>{[500, 1000, 2500].map(v => <Chip key={v} label={`₹${v}`} active={s.minPayout === v} onPress={() => set('minPayout', v)} />)}</View>
            <Text style={T.tiny}>CURRENCY</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10 }}>{(['INR', 'USD', 'EUR'] as const).map(v => <Chip key={v} label={v} active={s.currency === v} onPress={() => set('currency', v)} />)}</View>
            <Row icon="cash" title="Payout method" sub="Bank account ending 4021" />
            <Row icon="star" title="Default tip jar" sub="Goal ₹5,000 · visible" />
            <Row icon="user" title="Membership tiers" sub="Not set up" />
            <Row icon="text" title="Tax information" sub="PAN not added (required for payouts in India)" />
          </Card>
        </Section> : null}
        {show_('audit') ? <Section title="Audit trail (this device)">
          <Card>{st.audit.slice(0, 5).map(a => <Row key={a.id} icon="shield" title={a.action} sub={`${a.detail} · ${ago(a.at)}`} />)}{!st.audit.length ? <Text style={T.small}>No actions yet.</Text> : null}</Card>
        </Section> : null}
        {!sec ? <Btn kind="ghost" title="Reset demo data" icon="undo" style={{ marginTop: S.xl }} onPress={() => { st.reset(); show('Demo data reset'); }} /> : null}
        {!sec ? <MadeBy style={{ marginTop: 8 }} /> : null}
      </Screen>
      {toast}
    </View>
  );
}
