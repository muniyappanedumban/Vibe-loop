import { useLiveSync } from '../lib/sync';
import React, { useState } from 'react';
import { MadeBy } from '../components/MadeBy';
import { View, Text, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Chip, Row, Toggle, Section, Btn, useToast, Tag } from '../components/UI';
import { Icon } from '../components/Icon';
import { useStore } from '../store/useStore';
import { ago } from '../lib/util';
import { online, useSession, call } from '../lib/api';
import { bg, signOut, refresh } from '../lib/sync';
import { switchModule } from '../components/ModuleSwitch';

const REMOVED = new Set(['Tribes']);  // only routes that no longer exist; restored screens navigate normally
const KIND: Record<string, { icon: any; tint: string }> = { friend: { icon: 'users', tint: '#14B88D' }, ping: { icon: 'heart', tint: C.pink }, dm: { icon: 'chat', tint: '#14B88D' }, town: { icon: 'users', tint: C.tangerine }, reaction: { icon: 'chat', tint: C.violet }, approval: { icon: 'fingerprint', tint: C.pink }, earning: { icon: 'cash', tint: '#12A27C' }, system: { icon: 'flag', tint: C.tangerine }, loop: { icon: 'loops', tint: C.violet } };
export function Notifications({ navigation }: any) {
  useLiveSync();
  const st = useStore();
  const [f, setF] = useState('all'); const [older, setOlder] = useState<any[]>([]); const [more, setMore] = useState<boolean>(st.notices.length >= 100); const { toast, show } = useToast();
  const all = [...st.notices, ...older.filter(o => !st.notices.some(n => n.id === o.id))];
  const list = all.filter(n => f === 'all' || (f === 'unread' ? !n.read : n.kind === f));
  const remove = (id: string) => { if (online()) call('DELETE', `/notices/${id}`).catch(() => {}); useStore.setState(s => ({ notices: s.notices.filter(n => n.id !== id) }) as any); setOlder(o => o.filter(n => n.id !== id)); };
  const clearRead = () => { if (online()) call('DELETE', '/notices').then(() => show('Cleared read pings')).catch(e => show(e.message, 'err')); useStore.setState(s => ({ notices: s.notices.filter(n => !n.read) }) as any); setOlder(o => o.filter(n => !n.read)); };
  const loadOlder = () => { const last = all[all.length - 1]; if (!last) return; call<any>('GET', `/notices?before=${last.at}&limit=30`).then(r => { setOlder(o => [...o, ...r.items]); setMore(!!r.nextBefore); }).catch(e => show(e.message, 'err')); };
  return (
    <Screen>
      <Header title="Pings" sub={`${st.notices.filter(n => !n.read).length} unread`} right={<View style={{ alignItems: 'flex-end', gap: 4 }}><Pressable onPress={st.readAll}><Text style={{ color: C.violet, fontWeight: '700' }}>Mark all read</Text></Pressable><Pressable onPress={clearRead}><Text style={{ color: C.inkSoft, fontWeight: '700', fontSize: 12 }}>Clear read</Text></Pressable></View>} />
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: S.lg }}>{['all', 'unread', 'reaction', 'approval', 'earning', 'system'].map(k => <Chip key={k} label={k[0].toUpperCase() + k.slice(1)} active={f === k} onPress={() => setF(k)} />)}</View>
      {list.map(n => (
        <Card key={n.id} style={{ marginBottom: 10, padding: 6, paddingHorizontal: 12, borderColor: n.read ? C.line : C.violet }} onPress={() => { st.readNotice(n.id); const m = (n as any).module; if (m === 'chat') switchModule(navigation, 'chat', n.route ? { screen: n.route, params: n.params } : undefined); else if (n.route && !REMOVED.has(n.route)) navigation.navigate(n.route, n.params); }}>
          <Row icon={(KIND[n.kind] ?? KIND.system).icon} tint={(KIND[n.kind] ?? KIND.system).tint} title={n.title} sub={`${(n as any).module === 'chat' ? 'Chat · ' : ''}${n.body} · ${ago(n.at)}`} right={<View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>{!n.read ? <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: C.pink }} /> : null}<Pressable onPress={() => remove(n.id)} hitSlop={10} accessibilityLabel="Delete ping"><Icon name="close" size={16} color={C.inkSoft} /></Pressable></View>} />
        </Card>
      ))}
      {more && online() ? <Btn small kind="ghost" title="Load older pings" onPress={loadOlder} /> : null}
      {!list.length ? <Text style={T.small}>No pings here.</Text> : null}
    {toast}</Screen>
  );
}

export function Settings({ route, navigation }: any) {
  const sec: string | undefined = route?.params?.section; const show_ = (k: string) => !sec || sec === k;
  const st = useStore(); const s = st.settings; const set = st.setSetting;
  const { toast, show } = useToast();
  const exportData = () => {
    const data = JSON.stringify(useStore.getState(), null, 2);
    if (typeof document !== 'undefined') { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([data], { type: 'application/json' })); a.download = 'vibeloop-my-data.json'; a.click(); }
    show('Your data export is ready');
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={sec ? ({ account: "Account & security", privacy: "Privacy & data", notifications: "Notifications", creation: "Creation & costs", monetisation: "Monetisation", audit: "Audit trail" } as any)[sec] : "Control Room"} sub={sec ? "Control Room" : undefined} />
        {show_('account') ? <Section title="Account & security">
          <Card>
            <Row icon="user" title={st.user.name} sub={st.user.handle} />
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
          <Card>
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
        {show_('notifications') ? <Section title="Pings">
          <Card>
            {([['pushLoops', 'Loops'], ['pushReactions', 'Reactions'], ['pushEarnings', 'Earnings'], ['pushSystem', 'System'], ['quietHours', 'Quiet hours (22:00–07:00)']] as const).map(([k, t]) => <Row key={k} icon="bell" title={t} right={<Toggle value={s[k]} onChange={v => set(k, v)} label={t} />} />)}
            <Row icon="send" title="Email digest" sub="Weekly" />
          </Card>
        </Section> : null}
        {show_('creation') ? <Section title="Creation & costs">
          <Card>
            <Row icon="spark" title="AI features" sub={`Monthly cap ₹${s.aiMonthlyCap}`} right={<Toggle value={s.aiEnabled} onChange={v => set('aiEnabled', v)} label="AI features" />} />
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 8 }}>{[250, 500, 1000].map(v => <Chip key={v} label={`₹${v}`} active={s.aiMonthlyCap === v} onPress={() => set('aiMonthlyCap', v)} />)}</View>
            <Text style={T.tiny}>RENDER QUALITY</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10 }}>{(['720p', '1080p', '4K'] as const).map(v => <Chip key={v} label={v} active={s.renderQuality === v} onPress={() => set('renderQuality', v)} />)}</View>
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
