// Planned calls (features.callSchedule, OFF; server: call_plans.py). The card is a chat message whose ref says {type: 'callPlan', media, startsAt, title,
// remindMin, status}. Join starts the ordinary 1:1 or group call: there is one call engine. CallPlanNew plans one (date and time by MyPlans' When).
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { CC } from './theme';
import { CBtn, CCard, CChip, CHeader, CInput, CRow, CScreen, CToggleRow, useCToast } from './ui';
import { ChatIcon } from './ChatIcon';
import { useShown } from './vault';
import { withVault } from '../components/VaultGate';
import { useChat, Conv, Msg } from './useChat';
import { PartEnd } from './PartEnd';
import { call } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';
import { Ev } from '../lib/motionEvent';
import { When } from '../screens/MyPlans';
import { dateTime } from '../lib/locale';

type Plan = { type: 'callPlan'; media: 'audio' | 'video'; startsAt: number; title: string; remindMin: number; status: 'planned' | 'cancelled'; repeat?: 'weekly' };
const MIN = 60_000; export const JOIN_BEFORE = 5 * MIN; export const JOIN_FOR = 60 * MIN;
/** When Join works: from five minutes before to an hour after, and only for a plan that was not cancelled. */
export function joinOpen(p: { status: string; startsAt: number }, now: number): boolean { return p.status === 'planned' && p.startsAt - JOIN_BEFORE <= now && now < p.startsAt + JOIN_FOR; }
export function whenWords(at: number): string { return dateTime(at, { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }); }
const useOn = () => useConfig(s => (s.cfg.features as any)?.callSchedule === true && (s.cfg.features as any)?.calls !== false);

export function CallPlanCard({ msg, me }: { msg: Msg; me: boolean }) {
  const p = msg.ref as unknown as Plan; const navigation = useNavigation<any>(); const on = useOn(); const [now, setNow] = useState(Date.now()); const [busy, setBusy] = useState(false);
  const c = useChat(s => s.convs.find(x => x.id === msg.convId));
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 30_000); return () => clearInterval(t); }, []);
  const open = on && joinOpen(p, now) && !!c && !c.request && !c.self; const over = p.status === 'planned' && now >= p.startsAt + JOIN_FOR; const ink = me ? '#fff' : CC.ink;
  const join = () => c && (c.group ? navigation.navigate('GroupCall', { convId: c.id, media: p.media, title: c.title }) : navigation.navigate('Call', { peer: c.members[0], media: p.media }));
  const cancel = async () => { setBusy(true); try { await call('DELETE', `/call-plans/${msg.id}`); } catch { /* the card stays as it is; the next sync shows the truth */ } setBusy(false); };
  return (
    <Ev motionKey="hush.call_plan_card" kind="rise"><View style={{ width: 230, gap: 6 }} accessible accessibilityLabel={`${p.media === 'video' ? $t('app.chat.CallPlanCard.video_call', 'Video call') : $t('app.chat.CallPlanCard.voice_call', 'Voice call')} planned for ${whenWords(p.startsAt)}`}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><ChatIcon name={p.media === 'video' ? 'video' : 'phone'} size={18} color={ink} />
        <Text style={{ fontWeight: '700', color: ink, flex: 1 }}>{p.media === 'video' ? $t('app.chat.CallPlan.video', 'Video call') : $t('app.chat.CallPlan.voice', 'Voice call')}</Text></View>
      {p.title ? <Text style={{ color: ink }}>{p.title}</Text> : null}
      <Text style={{ color: ink, opacity: p.status === 'cancelled' ? 0.6 : 1, textDecorationLine: p.status === 'cancelled' ? 'line-through' : 'none' }}>{whenWords(p.startsAt)}</Text>
      {p.repeat === 'weekly' && p.status === 'planned' ? <Text style={{ color: ink, opacity: 0.8 }}>{$t('app.chat.CallPlan.every_week', 'Repeats every week')}</Text> : null}
      {p.status === 'cancelled' ? <Text style={{ color: ink, fontWeight: '700' }}>{$t('app.chat.CallPlan.cancelled', 'Cancelled')}</Text>
        : over ? <Text style={{ color: ink, opacity: 0.8 }}>{$t('app.chat.CallPlan.over', 'This call time has passed')}</Text>
        : open ? <Ev motionKey="hush.call_plan_join" kind="pop"><CBtn small icon={p.media === 'video' ? 'video' : 'phone'} title={$t('app.chat.CallPlan.join', 'Join')} onPress={join} /></Ev>
        : <Text style={{ color: ink, opacity: 0.8 }}>{$t('app.chat.CallPlan.opens', 'Join opens 5 minutes before')}</Text>}
      {me && on && p.status === 'planned' && !over ? <CBtn small kind="ink" disabled={busy} title={$t('app.chat.CallPlan.cancel', 'Cancel this call')} onPress={cancel} /> : null}
    </View></Ev>);
}

const DAY = 86_400_000, HALF = [[10, 0], [18, 30], [20, 0]] as const;
const on = (day: number, h: number, m: number) => { const d = new Date(Date.now() + day * DAY); d.setHours(h, m, 0, 0); return d.getTime(); };
/** 6:30 in the evening: today while it is still to come, else tomorrow. */
const evening = () => on(on(0, 18, 30) > Date.now() + 5 * MIN ? 0 : 1, 18, 30);
/** The next days and the usual times to tap; "Other" opens the date and time to type. */
function DayTime({ at, setAt }: { at: number | undefined; setAt: (v: number | undefined) => void }) {
  const [other, setOther] = useState(false); const d = new Date(at ?? evening()); const day = [0, 1, 2, 3].find(n => new Date(Date.now() + n * DAY).toDateString() === d.toDateString());
  const row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 8 };
  if (other) return <><When future from={at ?? evening()} onChange={setAt} /><View style={row}><CChip label={$t('app.chat.CallPlan.quick', 'Show the usual times')} onPress={() => { setOther(false); setAt(evening()); }} /></View></>;
  const times = HALF.filter(([h, m]) => on(day ?? 0, h, m) > Date.now() + MIN);
  return <>
    <Text style={{ color: CC.inkSoft }}>{$t('app.chat.CallPlan.day', 'Day')}</Text>
    <View style={row}>{[0, 1, 2, 3].filter(n => HALF.some(([h, m]) => on(n, h, m) > Date.now() + MIN)).map(n => <CChip key={n} active={n === day} label={n === 0 ? $t('app.chat.CallPlan.today', 'Today') : new Date(Date.now() + n * DAY).toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric' })}
      onPress={() => { const same = on(n, d.getHours(), d.getMinutes()); const first = HALF.find(([h, m]) => on(n, h, m) > Date.now() + MIN)!; setAt(same > Date.now() + MIN ? same : on(n, first[0], first[1])); }} />)}
      <CChip label={$t('app.chat.CallPlan.more_days', 'More')} onPress={() => setOther(true)} /></View>
    <Text style={{ color: CC.inkSoft }}>{$t('app.chat.CallPlan.time', 'Time')}</Text>
    <View style={row}>{times.map(([h, m]) => <CChip key={h} active={d.getHours() === h && d.getMinutes() === m} label={new Date(on(0, h, m)).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })} onPress={() => setAt(on(day ?? 0, h, m))} />)}
      <CChip label={$t('app.chat.CallPlan.other', 'Other')} onPress={() => setOther(true)} /></View></>;
}

const REMIND = [0, 5, 10, 15, 30, 60] as const;
/** Plan a call: choose the chat (unless one was given), voice or video, the time, a title and the reminder. Also the person's own on/off. */
// A hidden chat isn't listed; one opened from its own page is already behind the PIN.
function CallPlanNewScreen({ navigation, route }: any) {
  const on = useOn(); const shown = useShown(); const convs = useChat(s => s.convs).filter((c: Conv) => !c.request && (shown(c.id) || c.id === route?.params?.convId)); const { toast, show } = useCToast();
  const [cid, setCid] = useState<string | null>(route?.params?.convId ?? null); const [media, setMedia] = useState<'audio' | 'video'>('audio'); const [at, setAt] = useState<number | undefined>(evening);
  const [title, setTitle] = useState(''); const [remind, setRemind] = useState<number>(10); const [busy, setBusy] = useState(false); const [mine, setMine] = useState(true); const [weekly, setWeekly] = useState(false);
  useEffect(() => { if (on) call<{ on: boolean }>('GET', '/me/call-plans').then(r => setMine(r.on)).catch(() => {}); }, [on]);
  if (!on) return <CScreen><CHeader title={$t('app.chat.CallPlan.title', 'Plan a call')} /><Text style={{ color: CC.inkSoft }}>{$t('app.chat.CallPlan.off', 'Planned calls are not available right now.')}</Text></CScreen>;
  const c = convs.find(x => x.id === cid);
  const setOwn = async (v: boolean) => { setMine(v); try { await call('PUT', '/me/call-plans', { on: v }); } catch { setMine(!v); show($t('app.chat.CallPlan.notsaved', 'Could not save. Try again.')); } };
  const save = async () => {
    if (!c || !at) return; setBusy(true);
    try { await call('POST', `/conv/${c.id}/call-plans`, { media, startsAt: at, title: title.trim(), remindMin: remind, ...(weekly ? { repeat: 'weekly' } : {}) }); navigation.navigate('ChatRoom', { id: c.id }); }
    catch (e: any) { show(e?.message || $t('app.chat.CallPlan.failed', 'Could not plan the call. Try again.')); }
    setBusy(false);
  };
  return (<View style={{ flex: 1 }}><CScreen>
    <CHeader title={$t('app.chat.CallPlan.title', 'Plan a call')} sub={$t('app.chat.CallPlan.sub', 'Everyone in the chat gets a card and a reminder')} />
    <CCard style={{ gap: 10, marginBottom: 12 }}><CToggleRow value={mine} onChange={setOwn} label={$t('app.chat.CallPlan.mine', 'Planned calls and their reminders')} /></CCard>
    {mine ? <>
      <CCard style={{ gap: 10, marginBottom: 12 }}>
        <Text style={{ fontWeight: '700', color: CC.ink }}>{c ? (c.group ? c.title : c.members[0]?.name) : $t('app.chat.CallPlan.pick', 'Choose a chat')}</Text>
        {c ? (route?.params?.convId ? null : <CBtn small kind="ghost" title={$t('app.chat.CallPlan.change', 'Choose another chat')} onPress={() => setCid(null)} />)
          : convs.length ? convs.filter(x => shown(x.id)).slice(0, 40).map(x => <CRow key={x.id} icon={x.group ? 'friends' : 'chats'} title={x.group ? x.title : (x.members[0]?.name ?? '')} onPress={() => setCid(x.id)} />)
          : <PartEnd part="convs" none={<Text style={{ color: CC.inkSoft }}>{$t('app.chat.screens.Chats.no_chats_here_yet', 'No chats here yet')}</Text>} />}
      </CCard>
      {c ? <CCard style={{ gap: 10 }}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><CChip icon="phone" label={$t('app.chat.CallPlan.voice', 'Voice call')} active={media === 'audio'} onPress={() => setMedia('audio')} /><CChip icon="video" label={$t('app.chat.CallPlan.video', 'Video call')} active={media === 'video'} onPress={() => setMedia('video')} /></View>
        <DayTime at={at} setAt={setAt} />
        <CInput label={$t('app.chat.CallPlan.name', 'What it is about (optional)')} value={title} onChangeText={setTitle} maxLength={80} />
        <Text style={{ color: CC.inkSoft }}>{$t('app.chat.CallPlan.remind', 'Remind everyone')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{REMIND.map(m => <CChip key={m} label={m ? `${m} ${$t('app.chat.CallPlan.min', 'min before')}` : $t('app.chat.CallPlan.none', 'No reminder')} active={remind === m} onPress={() => setRemind(m)} />)}</View>
        <CToggleRow value={weekly} onChange={setWeekly} label={$t('app.chat.CallPlan.weekly', 'Repeat every week')} />
        {weekly ? <Text style={{ color: CC.inkSoft }}>{$t('app.chat.CallPlan.weekly_sub', 'Same day and time. Cancel the card to stop it.')}</Text> : null}
        <CBtn title={$t('app.chat.CallPlan.save', 'Plan the call')} disabled={busy || !at} onPress={save} />
      </CCard> : null}
    </> : null}
  </CScreen>{toast}</View>);
}
export const CallPlanNew = withVault('CallPlanNew', CallPlanNewScreen);
