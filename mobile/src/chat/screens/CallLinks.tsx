// EM-12-043 Hush call links (API backend/app/call_links.py, switch callLinks): make a time-limited link that lets
// someone call you without being friends first, and open one you were sent. Group-call links live in Group info (#353).
import { vfs } from '../../theme/tokens';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, View, Text, Share } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { chat, useChat } from '../useChat';
import { PartEnd } from '../PartEnd';
import { sayTo } from '../sayTo';
import { useVaultView } from '../vault';
import { shownChat } from '../../lib/vaultRules';
import { CAvatar } from '../ui';
import { ChatIcon } from '../ChatIcon';
import { CC } from '../theme';
import { CScreen, CHeader, CCard, CBtn, CChip, CRow, useCToast } from '../ui';
import { call } from '../../lib/api';
import { dateTime } from '../../lib/locale';

const off = (e: any) => (e?.status === 404 ? 'This isn’t switched on yet, or the link has expired.' : e?.message ?? $t('app.chat.screens.CallLinks.something_went_wrong', 'Something went wrong'));
const when = (t: number) => dateTime(new Date(t), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export function CallLinks() {
  const [media, setMedia] = useState<'audio' | 'video'>('audio'); const [hours, setHours] = useState(24); const [uses, setUses] = useState(1);
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useCToast();
  const [made, setMade] = useState<{ url: string; media: string; expiresAt: number } | null>(null); const [to, setTo] = useState(false); const [sent, setSent] = useState<Record<string, 'busy' | 'ok'>>({}); const friends = useChat(s => s.friends), convs = useChat(s => s.convs), vault = useVaultView(); useEffect(() => { chat.ensure(); }, []);
  const load = () => call<{ items: any[] }>('GET', '/calls/links').then(r => { setRows(r.items); setErr(null); }).catch(e => setErr(off(e)));
  usePulled(() => load());
  useEffect(() => { load(); }, []);
  const make = () => call<any>('POST', '/calls/links', { media, hours, uses }).then(r => { load(); setMade({ ...r, url: String(r.url).replace(/^vibeloop:/, 'loopvib:') }); setSent({}); setTo(false); }).catch(e => show(off(e), true));
  const words = (url: string) => `${$t('app.chat.screens.CallLinks.call_me', 'Call me on LoopVib Hush:')} ${url}`;
  const copy = () => made && Clipboard.setStringAsync(made.url).then(() => show($t('app.chat.screens.CallLinks.copied', 'Link copied'))).catch(() => show($t('app.chat.screens.CallLinks.not_copied', 'Could not copy the link'), true));
  const give = (id: string) => { if (!made || sent[id]) return; setSent(s => ({ ...s, [id]: 'busy' })); sayTo(id, words(made.url)).then(() => setSent(s => ({ ...s, [id]: 'ok' }))).catch(e => { setSent(({ [id]: _, ...s }) => s); show(e?.message ?? '', true); }); };
  const people = friends.filter(f => !convs.some(c => !c.group && c.members?.[0]?.id === f.id && !shownChat(vault, c.id))).slice(0, 60);
  const revoke = (id: string) => call('DELETE', `/calls/links/${id}`).then(() => { show($t('app.chat.screens.CallLinks.link_turned_off', 'Link turned off')); load(); }).catch(e => show(off(e), true));
  return (<View style={{ flex: 1, backgroundColor: CC.bg }}><CScreen>
    <CHeader title={$t("app.chat.screens.CallLinks.call_links", "Call links")} sub={$t("app.chat.screens.CallLinks.let_someone_call_you_for_a_while_even_if", "Let someone call you for a while, even if you aren't friends yet")} />
    {err ? <CCard><Text style={{ color: CC.inkSoft }}>{err}</Text></CCard> : <>
      <CCard style={{ marginBottom: 10 }}>
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>
          <CChip label={$t("app.chat.screens.CallLinks.voice", "Voice")} active={media === 'audio'} onPress={() => setMedia('audio')} /><CChip label={$t("app.chat.screens.CallLinks.video", "Video")} active={media === 'video'} onPress={() => setMedia('video')} />
        </View>
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 8 }}>{[1, 24, 168].map(h => <CChip key={h} label={h === 1 ? '1 hour' : h === 24 ? '1 day' : '1 week'} active={hours === h} onPress={() => setHours(h)} />)}</View>
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 10 }}>{[1, 5, 20].map(n => <CChip key={n} label={n === 1 ? $t('app.chat.screens.CallLinks.one_call', 'One call') : $t('app.chat.screens.CallLinks.n_calls', '{n} calls').replace('{n}', String(n))} active={uses === n} onPress={() => setUses(n)} />)}</View>
        <CBtn title={$t("app.chat.screens.CallLinks.make_link", "Make the link")} icon="link" onPress={make} />
        <Text style={{ color: CC.inkSoft, fontSize: vfs(12), marginTop: 8 }}>{$t("app.chat.screens.CallLinks.how_it_works", "The link rings you, and you let the person in by answering. They need a LoopVib account. Blocked people can't use it, and nobody can use it while you let no one call you. Turn a link off any time.")}</Text>
      </CCard>
      {made ? <CCard style={{ marginBottom: 10, gap: 10 }}>
        <Text accessibilityRole="header" style={{ color: CC.ink, fontSize: vfs(17), fontWeight: '800' }}>{$t('app.chat.screens.CallLinks.ready', 'Your link is ready')}</Text>
        <Text selectable style={{ color: CC.teal, fontWeight: '700' }}>{made.url}</Text>
        <Text style={{ color: CC.inkSoft }}>{`${made.media === 'video' ? $t('app.chat.CallPlan.video', 'Video call') : $t('app.chat.CallPlan.voice', 'Voice call')} · ${$t('app.chat.screens.CallLinks.ends', 'ends')} ${when(made.expiresAt)}`}</Text>
        <CBtn icon="send" title={$t('app.chat.screens.CallLinks.send_hush', 'Send in Hush')} onPress={() => setTo(v => !v)} />
        {to ? people.length ? people.map(f => <CRow key={f.id} lead={<CAvatar name={f.name} h={f.hue ?? 180} size={40} uri={f.avatar} />} title={f.name} sub={sent[f.id] === 'ok' ? $t('app.chat.screens.CallLinks.sent', 'Sent') : f.handle} onPress={() => give(f.id)} right={<ChatIcon name={sent[f.id] === 'ok' ? 'check' : 'send'} size={20} color={CC.teal} />} />) : <PartEnd part="friends" none={<Text style={{ color: CC.inkSoft }}>{$t('app.chat.screens.Parity.call_add_first', 'Add people first, then you can call them.')}</Text>} /> : null}
        <View style={{ flexDirection: 'row', gap: 8 }}><CBtn style={{ flex: 1 }} kind="ghost" icon="link" title={$t('app.chat.screens.CallLinks.copy', 'Copy link')} onPress={copy} /><CBtn style={{ flex: 1 }} kind="ghost" icon="share" title={$t('app.chat.screens.CallLinks.share', 'Share')} onPress={() => { Share.share({ message: words(made.url) }).catch(() => {}); }} /></View>
      </CCard> : null}
      {rows?.length ? <CCard>{rows.map(r => <CRow key={r.id} icon={r.media === 'video' ? 'video' : 'phone'} title={`…${r.endsWith} · ${r.used}/${r.uses} used`} sub={`Ends ${when(r.expiresAt)}`}
        right={<CBtn small kind="ghost" title={$t("app.chat.screens.CallLinks.turn_off", "Turn off")} onPress={() => revoke(r.id)} />} />)}</CCard> : rows ? <Text style={{ color: CC.inkSoft }}>{$t("app.chat.screens.CallLinks.no_active_links", "No active links.")}</Text> : null}
    </>}
  </CScreen>{toast}</View>);
}

/** Opened from vibeloop://open/CallLinkOpen?t=<token>. Shows who you'd call; Call redeems the link then rings them. */
export function CallLinkOpen({ route, navigation }: any) {
  const t: string = route?.params?.t ?? ''; const [p, setP] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); call<any>('GET', `/calls/links/${encodeURIComponent(t)}/preview`).then(setP).catch(e => setErr(off(e))); }; useEffect(load, [t]);
  const go = () => call<any>('POST', `/calls/links/${encodeURIComponent(t)}/redeem`).then(r => navigation.replace('Call', { peer: p.owner, media: r.media })).catch(e => setErr(off(e)));
  return (<View style={{ flex: 1, backgroundColor: CC.bg }}><CScreen>
    <CHeader title={$t("app.chat.screens.CallLinks.call_link", "Call link")} />
    {err ? <CCard style={{ gap: 10 }}><Text style={{ color: CC.inkSoft }} accessibilityLiveRegion="polite">{err}</Text><CBtn small kind="ghost" title={$t('app.components.UI.try_again', 'Try again')} onPress={load} /></CCard> : null}
    {!err && !p ? <ActivityIndicator accessibilityLabel={$t('app.components.UI.loading', 'Loading')} color={CC.inkSoft} style={{ marginTop: 24 }} /> : null}
    {!err && p ? <CCard>
      <Text style={{ color: CC.ink, fontSize: vfs(20), fontWeight: '800' }}>{p.owner.name}</Text>
      <Text style={{ color: CC.inkSoft, marginBottom: 12 }}>{p.owner.handle} · {p.media === 'video' ? 'Video call' : 'Voice call'} · link ends {when(p.expiresAt)}</Text>
      <CBtn title={p.media === 'video' ? 'Start video call' : 'Start voice call'} icon={p.media === 'video' ? 'video' : 'phone'} onPress={go} />
    </CCard> : null}
  </CScreen></View>);
}
