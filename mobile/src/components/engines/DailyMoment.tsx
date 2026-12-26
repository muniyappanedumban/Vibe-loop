// Daily moment (features.dailyMoment, OFF): once a day, at a minute nobody knows before, everybody takes a photo of what they see. Friends' photos open after mine is in (unless the admin lets them be seen any time).
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Pressable, Text, View, useWindowDimensions } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { call } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { confirm } from '../../lib/dialog';
import { boxH, clock, secsLeft } from '../../lib/friendRules';
import { pickMedia } from '../../lib/media';
import { mediaUri } from '../../lib/mediaUri';
import { bellOn, setBell, turnBell } from '../../lib/momentBell';
import { useScreenFocused } from '../../lib/oneSound';
import { uploadMedia } from '../../lib/uploads';
import { usePulled } from '../../lib/usePulled';
import { ago } from '../../lib/util';
import { S, T, vfs } from '../../theme/tokens';
import { Avatar, Btn, ToggleRow, useToast } from '../UI';
import { Icon } from '../Icon';
import { ListLoading } from '../ListStates';
import { ReportFlag } from '../ReportFlag';
const K = 'app.components.engines.DailyMoment.', HOT = '#D93A1C';      // the page's #ff4d2e, dark enough to read on the cream ground
type Who = { id: string; name: string; hue: number; avatar?: string | null }; type Mate = { person: Who; id: string; at: number; late: boolean; url: string | null };
type Day = { day: string; at: number; sec: number; now: number; open: boolean; mine: { url: string; at: number; late: boolean } | null; friends: Mate[]; next: number[] };
export function DailyMoment(_p: any) {
  const [d, setD] = useState<Day | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [bell, setBellOn] = useState(false); const [big, setBig] = useState<string | null>(null); const off = useRef(0); const [now, setNow] = useState(() => Date.now()); const here = useScreenFocused(); const { show, toast } = useToast(); const win = useWindowDimensions();
  const put = useCallback((r: Day) => { off.current = r.now - Date.now(); setNow(Date.now()); setD(r); setErr(null); setBell(r.next); }, []); const load = useCallback(() => { call<Day>('GET', '/moment').then(put).catch(e => setErr(e.message)); bellOn().then(setBellOn); }, [put]); useFocusEffect(load); usePulled(load);
  const left = d ? secsLeft(d.at, d.sec, now + off.current) : 0; const nextIn = d?.next[0] ? d.next[0] - (now + off.current) : 0;
  useEffect(() => { if (!here || !left) return; const t = setInterval(() => setNow(Date.now()), 500); return () => clearInterval(t); }, [here, left > 0, d?.day]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!here || !(nextIn > 0) || nextIn > 3_600_000) return; const t = setTimeout(load, nextIn + 800); return () => clearTimeout(t); }, [here, d?.day, d?.now]);   // eslint-disable-line react-hooks/exhaustive-deps
  const take = async () => { if (busy) return; setBusy(true); try { const p = await pickMedia('camera', 'images'); if (!p) return; const up = await uploadMedia(p.uri, p.mime ?? 'image/jpeg', p.name ?? 'moment.jpg'); put(await call<Day>('POST', '/moment', { mediaUrl: up.url })); } catch (e: any) { show(e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.'), 'err'); load(); } finally { setBusy(false); } };
  const back = async () => { if (!(await confirm({ title: $t(K + 'back_q', 'Take your photo back?'), message: $t(K + 'back_why', 'It is deleted, and your friends can’t see it any more.'), ok: $t(K + 'back', 'Take my photo back'), destructive: true }))) return; try { await call('DELETE', '/moment'); load(); } catch (e: any) { show(e.message, 'err'); } };
  const ring = async (v: boolean) => { setBellOn(v); if (!(await turnBell(v, d?.next)) && v) { setBellOn(false); show($t(K + 'no_ring', 'This phone doesn’t allow notifications from LoopVib. Turn them on in the phone’s settings.'), 'err'); } };
  if (err && !d) return <View style={{ gap: S.sm }}><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={load} /></View>; if (!d) return <ListLoading />;
  const W = Math.min(win.width - S.lg * 2, 460), gap = 7, w = (W - 28 - gap * 2) / 3, h = Math.max(96, boxH(d.friends.length + 1, 330) * 1.25); const see = d.friends.find(f => f.id === big && f.url); const count = d.friends.filter(f => f.url).length;
  const Lock = <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Icon name="lock" size={22} color="#fff" /></View>; const tag = (n: string, p: Who | null, late: boolean) => <View pointerEvents="none" style={{ position: 'absolute', left: 5, right: 5, top: 5, flexDirection: 'row', alignItems: 'center', gap: 4 }}>{p ? <Avatar name={p.name} hue={p.hue} uri={p.avatar ?? undefined} size={22} /> : null}<Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ flexShrink: 1, color: '#fff', fontSize: vfs(12), fontWeight: '700', textShadowColor: 'rgba(0,0,0,.7)', textShadowRadius: 4 }}>{n}{late ? ` · ${$t(K + 'late', 'late')}` : ''}</Text></View>;
  return <View style={{ gap: S.md }}><View style={{ alignSelf: 'center', width: W, borderRadius: 24, padding: 14, backgroundColor: '#FDF6E9', gap: 10 }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}><Text accessibilityRole="header" style={{ flexShrink: 1, fontSize: vfs(26), fontWeight: '900', color: HOT }}>{left && !d.mine ? $t(K + 'now', 'Now!') : $t(K + 'today', 'Today’s moment')}</Text>
      {d.mine ? <Text style={{ flexShrink: 1, fontSize: vfs(14), fontWeight: '800', color: '#0D6B42' }}>{d.mine.late ? $t(K + 'posted_late', 'Posted late') : $t(K + 'in_time', 'Posted in time')}</Text> : left ? <Text accessibilityLabel={$t(K + 'left', '{n} seconds left').replace('{n}', String(left))} style={{ fontSize: vfs(24), fontWeight: '900', color: left < 20 ? HOT : '#1F1826', fontVariant: ['tabular-nums'] }}>{clock(left)}</Text> : null}</View>
    {left && !d.mine ? <View style={{ height: 6, borderRadius: 3, backgroundColor: '#EADFCA', overflow: 'hidden' }}><View style={{ height: 6, borderRadius: 3, backgroundColor: HOT, width: `${(100 * left) / d.sec}%` }} /></View> : null}
    {see ? <View style={{ borderRadius: 16, overflow: 'hidden', backgroundColor: '#fff' }}><Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'close', 'Close the photo')} onPress={() => setBig(null)}><Image source={{ uri: mediaUri(see.url)! }} accessibilityLabel={$t(K + 'photo_of', 'The moment of {name}').replace('{name}', see.person.name)} style={{ width: W - 28, height: W * 1.1, backgroundColor: '#1F1826' }} resizeMode="contain" /></Pressable><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, padding: 10 }}><Avatar name={see.person.name} hue={see.person.hue} uri={see.person.avatar ?? undefined} size={30} /><Text style={{ flex: 1, color: '#1F1826', fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{see.person.name} · {ago(see.at)}</Text><ReportFlag type="moment" id={see.id} /></View></View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap }}>
      {d.mine ? <View style={{ width: w, height: h, borderRadius: 14, overflow: 'hidden', backgroundColor: '#1F1826' }}><Image source={{ uri: mediaUri(d.mine.url)! }} accessibilityLabel={$t(K + 'mine', 'Your moment')} style={{ width: w, height: h }} />{tag($t(K + 'you', 'You'), null, d.mine.late)}</View>
        : <Pressable onPress={take} disabled={busy} accessibilityRole="button" accessibilityLabel={$t(K + 'take', 'Take your photo')} style={{ width: w, height: h, borderRadius: 14, borderWidth: 2, borderStyle: 'dashed', borderColor: HOT, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' }}><Icon name="plus" size={26} color={HOT} /></Pressable>}
      {d.friends.map(f => <Pressable key={f.id} disabled={!f.url} onPress={() => setBig(f.id)} accessibilityRole="button" accessibilityLabel={f.url ? $t(K + 'photo_of', 'The moment of {name}').replace('{name}', f.person.name) : $t(K + 'locked', '{name}, opens after you post').replace('{name}', f.person.name)} style={{ width: w, height: h, borderRadius: 14, overflow: 'hidden', backgroundColor: `hsl(${f.person.hue}, 45%, 45%)` }}>{f.url ? <Image source={{ uri: mediaUri(f.url)! }} style={{ width: w, height: h }} /> : Lock}{tag(f.person.name.split(' ')[0], f.person, f.late)}</Pressable>)}</View>
    <Text accessibilityLiveRegion="polite" style={{ textAlign: 'center', fontSize: vfs(14), fontWeight: '700', color: '#1F1826' }}>{!d.friends.length ? $t(K + 'nobody', 'None of your friends has posted yet.') : count ? $t(K + 'open_n', '{n} friends unlocked').replace('{n}', String(count)) : $t(K + 'wait_n', '{n} friends posted. Yours opens them.').replace('{n}', String(d.friends.length))}</Text></View>
    {d.mine ? <Btn kind="ghost" title={$t(K + 'back', 'Take my photo back')} onPress={back} /> : <Btn icon="camera" title={busy ? $t(K + 'sending', 'Sending…') : left ? $t(K + 'take', 'Take your photo') : $t(K + 'take_late', 'Post late')} disabled={busy} onPress={take} />}
    <ToggleRow label={$t(K + 'bell', 'Ring when the moment comes')} value={bell} onChange={ring} /><Text style={T.small}>{$t(K + 'why', 'One photo a day, at a minute nobody knows before. Only your friends see it, and it is gone after a day.')}{d.open || !d.friends.length ? '' : ` ${$t(K + 'first', 'Their photos open when yours is in.')}`}</Text>{toast}</View>;
}
