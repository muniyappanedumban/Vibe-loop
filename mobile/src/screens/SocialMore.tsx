// Six features people know from other apps (owner's yes, 16 Dec). Every switch is OFF and each person may switch each off. Server: social_more.py.
// Here: videos for two friends, quiet time from strangers, posts behind a secret code, stickers from a photo, pictures on poll choices.
import { useFestival } from '../components/FestivalDay';
import { DoodleMaker, useDoodleStickers } from '../engines/Doodle';
import { vsp } from '../theme/tokens';
import { t as $t, useSwitch } from '../lib/config';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { CC } from '../chat/theme'; import { ct } from '../chat/ui';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { CALM_HOURS, calmLeft } from '../lib/socialMore';
import { Btn, Card, Field, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { DropGrid } from '../components/DropGrid';
import { Icon } from '../components/Icon';
import { OffNote } from '../components/OffNote';
import { SlideBar } from '../components/SlideBar';
import { useEngineValues } from '../lib/socialEngines';
import { date } from '../lib/locale';

type Show = (m: string, k?: 'err') => void;
const abs = (u: string) => (u.startsWith('/') ? useSession.getState().apiUrl + u : u);

/** Videos for two. Without an id: the friends who have it, and those to ask. */
type Duo = { user: { id: string; name: string; handle?: string }; state: 'on' | 'asked' | 'asks' };
export function DuoFeed({ navigation, route }: any) {
  const on = useSwitch('duoFeed'); const id: string | undefined = route?.params?.id; const { toast, show } = useToast(); const turn = useRef(0);
  const [duos, setDuos] = useState<Duo[] | null>(null); const [friends, setFriends] = useState<any[] | null>(null); const [noFriends, setNoFriends] = useState<string | null>(null); const [items, setItems] = useState<any[] | null>(null); const [next, setNext] = useState<number | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const mine = duos?.find(d => d.user.id === id); const state = mine?.state;
  const list = useCallback(() => { const me = scope(); setErr(null); if (!on || !online()) return; call<{ items: Duo[] }>('GET', '/me/duo').then(r => { if (same(me)) setDuos(r.items); }).catch(e => { if (same(me)) setErr(e.message); });
    if (!id) { setNoFriends(null); call<any>('GET', '/friends').then(r => { if (same(me)) setFriends(r?.friends ?? []); }).catch(e => { if (same(me)) setNoFriends(e.message); }); } }, [on, id]);
  useEffect(() => { setDuos(null); setItems(null); list(); }, [list]);
  const feed = useCallback((off: number) => { const me = scope(), n = ++turn.current; setErr(null);
    call<{ items: any[]; next: number | null }>('GET', `/me/duo/${id}/feed?off=${off}`).then(r => { if (n === turn.current && same(me)) { setItems(x => (off && x ? [...x, ...r.items.filter(p => !x.some(y => y.id === p.id))] : r.items)); setNext(r.next); } }).catch(e => { if (n === turn.current && same(me)) setErr(e.message); }); }, [id]);
  useEffect(() => { if (id && state === 'on') feed(0); }, [id, state, feed]);
  const act = async (m: 'POST' | 'DELETE', uid: string, said: string) => { if (busy) return; setBusy(true); const me = scope(); try { await call(m, `/me/duo/${uid}`); if (same(me)) { show(said); setItems(null); list(); } } catch (e: any) { if (same(me)) show(e.message, 'err'); } finally { setBusy(false); } };
  const title = $t('app.screens.SocialMore.duo', "Videos for two");
  if (!on) return <Screen><Header title={title} /><OffNote text={$t('app.screens.SocialMore.off', "This isn’t available right now.")} of={['duoFeed']} /></Screen>;
  if (!id) return <><Screen><Header title={title} sub={$t('app.screens.SocialMore.duo_sub', "Picked for you and a friend, when you both say yes")} />
    <LoadState loading={!duos && !err} err={err} onRetry={list} offline={!online()} />
    {(duos ?? []).map(d => <Row key={d.user.id} icon="users" title={d.user.name} sub={d.state === 'on' ? $t('app.screens.SocialMore.duo_on', "Ready to watch") : d.state === 'asked' ? $t('app.screens.SocialMore.duo_asked', "Waiting for their yes") : $t('app.screens.SocialMore.duo_asks', "Wants to watch with you")} onPress={() => navigation.push('DuoFeed', { id: d.user.id })} />)}
    {duos && !friends ? <LoadState loading={!noFriends} err={noFriends} onRetry={list} /> : null}
    {duos && friends?.some(f => !duos.some(d => d.user.id === f.id)) ? <Section title={$t('app.screens.SocialMore.duo_ask_friend', "Ask a friend")}>{friends.filter(f => !duos.some(d => d.user.id === f.id)).slice(0, 50).map(f => <Row key={f.id} icon="user" title={f.name} sub={f.handle ? '@' + String(f.handle).replace(/^@/, '') : undefined} right={<Btn small kind="ghost" title={$t('app.screens.SocialMore.ask', "Ask")} disabled={busy} onPress={() => act('POST', f.id, $t('app.screens.SocialMore.duo_sent', "Asked. It starts when they say yes"))} />} />)}</Section> : null}
    {duos && !duos.length && friends && !friends.length ? <Text style={T.small}>{$t('app.screens.SocialMore.duo_none', "Add a friend first, then ask them here.")}</Text> : null}
  </Screen>{toast}</>;
  return <><Screen onEndReached={() => { if (next !== null && state === 'on') feed(next); }}><Header title={mine ? $t('app.screens.SocialMore.duo_with', "You and {name}").replace('{name}', mine.user.name) : title} sub={$t('app.screens.SocialMore.duo_both', "Videos that suit you both")} />
    <LoadState loading={!err && (!duos || (state === 'on' && !items))} err={err} onRetry={() => (state === 'on' ? feed(0) : list())} offline={!online()} empty={items && !items.length ? $t('app.screens.SocialMore.duo_empty', "Nothing new for you both just now. Look again later.") : null} />
    {duos && state !== 'on' ? <Card><Text style={T.body}>{state === 'asked' ? $t('app.screens.SocialMore.duo_wait', "You asked. It starts when they say yes.") : state === 'asks' ? $t('app.screens.SocialMore.duo_wants', "{name} wants to watch videos picked for you both.").replace('{name}', mine?.user.name ?? '') : $t('app.screens.SocialMore.duo_start', "Ask your friend to watch videos picked for you both.")}</Text>
      <Text style={[T.small, { marginVertical: S.sm }]}>{$t('app.screens.SocialMore.duo_private', "Nobody is told whose likes brought a video, and either of you can stop any time.")}</Text>
      {state === 'asked' ? null : <Btn title={state === 'asks' ? $t('app.screens.SocialMore.yes', "Yes, start") : $t('app.screens.SocialMore.ask', "Ask")} disabled={busy} onPress={() => act('POST', id, state === 'asks' ? $t('app.screens.SocialMore.duo_started', "Ready to watch together") : $t('app.screens.SocialMore.duo_sent', "Asked. It starts when they say yes"))} />}
      {state === 'asks' || state === 'asked' ? <Btn kind="ghost" style={{ marginTop: S.sm }} title={state === 'asks' ? $t('app.screens.SocialMore.no', "No thanks") : $t('app.screens.SocialMore.take_back', "Take it back")} disabled={busy} onPress={() => act('DELETE', id, $t('app.screens.SocialMore.done', "Done"))} /> : null}</Card> : null}
    {items?.length ? <DropGrid posts={items} navigation={navigation} /> : null}
    {state === 'on' ? <Btn kind="ghost" style={{ marginTop: S.md }} title={$t('app.screens.SocialMore.duo_stop', "Stop for both of us")} disabled={busy} onPress={() => act('DELETE', id, $t('app.screens.SocialMore.duo_stopped', "Stopped. Your friend isn't told"))} /> : null}
  </Screen>{toast}</>;
}

/** Privacy settings: nobody new for 1, 3 or 7 days. It ends by itself. */
export function CalmCard({ show }: { show: Show }) {
  const on = useSwitch('calmTime'); const [until, setUntil] = useState<number | null | undefined>(undefined); const [busy, setBusy] = useState(false); const [, tick] = useState(0);
  useEffect(() => { if (!on || !online()) return; let live = true; const me = scope(); call<{ until: number | null }>('GET', '/me/calm').then(r => { if (live && same(me)) setUntil(r.until); }).catch(() => {}); const t = setInterval(() => tick(x => x + 1), 60_000); return () => { live = false; clearInterval(t); }; }, [on]);
  if (!on || !online() || until === undefined) return null;
  const left = calmLeft(until, Date.now());
  const set = async (hours: number) => { if (busy) return; setBusy(true); const me = scope(); try { const r = await call<{ until: number | null }>('PUT', '/me/calm', { hours }); if (same(me)) { setUntil(r.until); show(hours ? $t('app.screens.SocialMore.calm_started', "Quiet time started") : $t('app.screens.SocialMore.calm_ended', "Quiet time ended")); } } catch (e: any) { if (same(me)) show(e.message, 'err'); } finally { setBusy(false); } };
  return <View style={{ marginVertical: S.md }}><Text style={T.h3}>{$t('app.screens.SocialMore.calm', "Quiet time from strangers")}</Text>
    <Text style={[T.small, { marginVertical: S.sm }]}>{$t('app.screens.SocialMore.calm_sub', "Only friends and people you follow can start a chat, add you to a group or send a friend request. Comments from others wait for you. Nobody is told.")}</Text>
    {left ? <View style={{ gap: S.sm }}><Text style={T.body} accessibilityLiveRegion="polite">{(left.days ? $t('app.screens.SocialMore.calm_days', "On for {n} more days") : $t('app.screens.SocialMore.calm_hours', "On for {n} more hours")).replace('{n}', String(left.days || left.hours))}</Text><Btn small kind="ghost" title={$t('app.screens.SocialMore.calm_end', "End it now")} disabled={busy} onPress={() => set(0)} /></View>
      : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{CALM_HOURS.map(h => <Btn key={h} small kind="ghost" title={h === 24 ? $t('app.screens.SocialMore.one_day', "1 day") : h === 72 ? $t('app.screens.SocialMore.three_days', "3 days") : $t('app.screens.SocialMore.week', "7 days")} disabled={busy} onPress={() => set(h)} />)}</View>}</View>;
}

/** The author locks an own post with a code. */
export function LockPost({ route, navigation }: any) {
  const on = useSwitch('codePosts'); const id = String(route?.params?.id ?? ''); const { toast, show } = useToast(); const [v, setV] = useState<{ on: boolean; hint: string; opened: number } | null>(null); const [err, setErr] = useState<string | null>(null); const [code, setCode] = useState(''); const [hint, setHint] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { const me = scope(); setErr(null); if (online()) call<any>('GET', `/posts/${encodeURIComponent(id)}/code`).then(r => { if (same(me)) { setV(r); setHint(r.hint); } }).catch(e => { if (same(me)) setErr(e.message); }); }, [id]);
  useEffect(load, [load]);
  const title = $t('app.screens.SocialMore.lock', "Secret code"); if (!on && !v?.on) return <Screen><Header title={title} /><OffNote text={$t('app.screens.SocialMore.off', "This isn’t available right now.")} of={['codePosts']} /></Screen>;
  const act = async (f: () => Promise<any>, said: string) => { if (busy) return; setBusy(true); const me = scope(); try { await f(); if (same(me)) { show(said); setCode(''); load(); } } catch (e: any) { if (same(me)) show(e.message, 'err'); } finally { setBusy(false); } };
  return <><Screen><Header title={title} sub={$t('app.screens.SocialMore.lock_sub', "Only people who know the code can open this post")} />
    <LoadState loading={!v && !err} err={err} onRetry={load} offline={!online()} />
    {v ? <Card>{v.on ? <Text style={[T.body, { marginBottom: S.sm }]}>{$t('app.screens.SocialMore.lock_on', "Locked. Opened by {n} people so far.").replace('{n}', String(v.opened))}</Text> : <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.screens.SocialMore.lock_what', "The post leaves everybody’s feed. Your profile shows a locked tile with your hint, and the right code opens it.")}</Text>}
      {on ? <><Field label={v.on ? $t('app.screens.SocialMore.new_code', "New code") : $t('app.screens.SocialMore.code', "Code")} value={code} onChangeText={setCode} maxLength={40} autoCapitalize="none" autoCorrect={false} />
        <Field label={$t('app.screens.SocialMore.hint', "Hint people see")} value={hint} onChangeText={setHint} maxLength={80} />
        <Btn title={v.on ? $t('app.screens.SocialMore.change_code', "Change the code") : $t('app.screens.SocialMore.lock_it', "Lock this post")} icon="lock" disabled={busy || code.trim().length < 4} onPress={() => act(() => call('PUT', `/posts/${encodeURIComponent(id)}/code`, { code, hint }), $t('app.screens.SocialMore.locked', "Locked with your code"))} />
        <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.screens.SocialMore.lock_note', "At least 4 letters or numbers; big and small letters count the same. We can’t show you the code again.")}</Text></> : null}
      {v.on ? <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t('app.screens.SocialMore.stop_code', "Stop the code")} disabled={busy} onPress={() => act(() => call('DELETE', `/posts/${encodeURIComponent(id)}/code`), $t('app.screens.SocialMore.stopped', "The code no longer works"))} /> : null}
      {v.on ? <Btn kind="ghost" style={{ marginTop: S.sm }} title={$t('app.screens.SocialMore.who_sees', "See and change who can open it")} onPress={() => navigation.navigate('EditPost', { id })} /> : null}</Card> : null}
  </Screen>{toast}</>;
}

/** On somebody's profile: their locked posts, with the hint. The right code opens the post. */
export function CodePosts({ uid, navigation, show }: { uid: string; navigation: any; show: Show }) {
  const on = useSwitch('codePosts'); const [items, setItems] = useState<{ id: string; hint: string; at: number }[]>([]); const [open, setOpen] = useState<string | null>(null); const [code, setCode] = useState(''); const [busy, setBusy] = useState(false); const [said, setSaid] = useState<string | null>(null);
  useEffect(() => { setItems([]); setOpen(null); if (!on || !uid || !online()) return; let live = true; const me = scope(); call<any>('GET', `/users/${encodeURIComponent(uid)}/code-posts`).then(r => { if (live && same(me)) setItems(r.items); }).catch(() => {}); return () => { live = false; }; }, [on, uid]);
  if (!on || !items.length) return null;
  const go = async (id: string) => { if (busy || !code.trim()) return; setBusy(true); setSaid(null); const me = scope(); try { await call('POST', `/posts/${encodeURIComponent(id)}/unlock`, { code }); if (same(me)) { setItems(x => x.filter(y => y.id !== id)); setOpen(null); setCode(''); show($t('app.screens.SocialMore.opened', "Opened for you")); navigation.navigate('PostDetail', { id }); } } catch (e: any) { if (same(me)) setSaid(e.message); } finally { setBusy(false); } };
  return <Section title={$t('app.screens.SocialMore.locked_posts', "Locked posts")}>{items.map(p => <Card key={p.id} style={{ marginBottom: S.sm }}>
    <Row icon="lock" title={p.hint || $t('app.screens.SocialMore.no_hint', "Opens with a secret code")} sub={date(new Date(p.at), { day: 'numeric', month: 'short' })} onPress={() => { setOpen(open === p.id ? null : p.id); setCode(''); setSaid(null); }} />
    {open === p.id ? <View style={{ marginTop: S.sm }}><Field label={$t('app.screens.SocialMore.enter_code', "Enter the code")} value={code} onChangeText={setCode} maxLength={40} autoCapitalize="none" autoCorrect={false} onSubmitEditing={() => { go(p.id); }} />
      {said ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{said}</Text> : null}
      <Btn small title={$t('app.screens.SocialMore.open', "Open")} disabled={busy || !code.trim()} onPress={() => { go(p.id); }} /><Text style={[T.small, { marginTop: S.sm }]}>{$t('app.screens.SocialMore.they_see', "Its author can see who opened it.")}</Text></View> : null}</Card>)}</Section>;
}

/** Stickers cut from one's own photos, in the sticker part of a chat. */
type Stick = { id: string; url: string; show: string };
export function PhotoStickers({ onSend }: { onSend: (url: string) => void }) {
  const edge = useSwitch('cutoutBorder'); const own = useEngineValues('cutoutBorder'); const [rim, setRim] = useState(own.cutRim); const [sense, setSense] = useState(own.cutSense); const last = useRef<{ url: string; stick: string } | null>(null);
  const doodles = useDoodleStickers(), [draw, setDraw] = useState(false);      // drawn by hand (engines/Doodle.tsx, OFF)
  const fest = useFestival(), on = useSwitch('photoSticker'); const [items, setItems] = useState<Stick[]>([]); const [made, setMade] = useState<Stick | null>(null); const [busy, setBusy] = useState(false); const [said, setSaid] = useState<string | null>(null);
  useEffect(() => { if (!on || !online()) return; let live = true; const me = scope(); call<{ items: Stick[] }>('GET', '/me/photo-stickers').then(r => { if (live && same(me)) setItems(r.items); }).catch(() => {}); return () => { live = false; }; }, [on]);
  if (!on) return null;
  const make = async () => { if (busy) return; setSaid(null); const me = scope(); try { const f = await pickMedia('gallery', 'images'); if (!f) return; setBusy(true); const up = await uploadMedia(f.uri, f.mime, f.name); const s = await call<Stick>('POST', '/media/photo-sticker', { url: up.url, ...(edge ? { rim, sense } : {}) }); if (same(me)) { last.current = { url: up.url, stick: s.id }; setMade(s); setItems(x => [s, ...x]); } } catch (e: any) { if (same(me)) setSaid(e.message); } finally { setBusy(false); } };
  // the same photo cut again with the new border; the one before it goes
  const again = async () => { const l = last.current; if (!l || busy) return; setSaid(null); setBusy(true); const me = scope(); try { const s = await call<Stick>('POST', '/media/photo-sticker', { url: l.url, rim, sense }); if (same(me)) { last.current = { url: l.url, stick: s.id }; setMade(s); setItems(x => [s, ...x.filter(y => y.id !== l.stick)]); } await call('DELETE', `/me/photo-stickers/${l.stick}`).catch(() => {}); } catch (e: any) { if (same(me)) setSaid(e.message); } finally { setBusy(false); } };
  const today = async () => { if (busy || !fest) return; setSaid(null); setBusy(true); const me = scope(); try { const s = await call<Stick>('POST', '/me/festivals/sticker', { id: fest.id }); if (same(me)) { setMade(s); setItems(x => [s, ...x]); } } catch (e: any) { if (same(me)) setSaid(e.message); } finally { setBusy(false); } };      // the scene of today's festival (festivalLooks, OFF)
  const drop = async (s: Stick) => { const me = scope(); try { await call('DELETE', `/me/photo-stickers/${s.id}`); if (same(me)) { setItems(x => x.filter(y => y.id !== s.id)); setMade(m => (m?.id === s.id ? null : m)); } } catch (e: any) { if (same(me)) setSaid(e.message); } };
  return <View style={{ marginBottom: S.md }}>
    {made ? <View style={{ alignItems: 'center', marginBottom: S.sm }}><Image source={{ uri: abs(made.show) }} style={{ width: 160, height: 160 }} resizeMode="contain" accessibilityLabel={$t('app.screens.SocialMore.your_sticker', "Your new sticker")} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t('app.screens.SocialMore.send', "Send")} icon="send" onPress={() => { onSend(made.url); setMade(null); }} /><Btn small kind="ghost" title={$t('app.screens.SocialMore.remove', "Remove")} onPress={() => drop(made)} />{edge && last.current?.stick === made.id ? <Btn small kind="ghost" title={$t('app.screens.SocialMore.cut_again', "Cut again")} disabled={busy} onPress={again} /> : null}</View></View> : null}
    {edge ? <View style={{ marginBottom: S.sm }}><SlideBar label={$t('app.screens.SocialMore.border', "White border")} min={0} max={10} step={1} unit="" value={rim} onChange={setRim} /><SlideBar label={$t('app.screens.SocialMore.closeness', "Cut closer")} min={4} max={60} step={2} unit="" value={sense} onChange={setSense} /></View> : null}
    {items.length ? <ScrollView horizontal keyboardShouldPersistTaps="handled" showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingBottom: vsp(10) }}>{items.filter(x => x.id !== made?.id).map(x => <View key={x.id} style={{ alignItems: 'center' }}>
      <Pressable accessibilityRole="button" accessibilityLabel={$t('app.screens.SocialMore.send_sticker', "Send this photo sticker")} onPress={() => onSend(x.url)}><Image source={{ uri: abs(x.show) }} style={{ width: 76, height: 76 }} resizeMode="contain" /></Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel={$t('app.screens.SocialMore.remove_sticker', "Remove this photo sticker")} hitSlop={8} onPress={() => drop(x)} style={{ padding: vsp(8) }}><Text style={T.small}>{$t('app.screens.SocialMore.remove', "Remove")}</Text></Pressable></View>)}</ScrollView> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" icon="image" title={busy ? $t('app.screens.SocialMore.cutting', "Cutting it out…") : $t('app.screens.SocialMore.from_photo', "Make one from a photo")} disabled={busy} onPress={make} />{fest?.pic && !fest.local ? <Btn small kind="ghost" icon="spark" title={$t('app.screens.SocialMore.fest_sticker', "Make a sticker of {name}").replace('{name}', fest.name)} disabled={busy} onPress={today} /> : null}{doodles ? <Btn small kind="ghost" icon="palette" title={$t('app.engines.Doodle.title', 'Draw a sticker')} disabled={busy} onPress={() => setDraw(true)} /> : null}</View>
    {draw ? <DoodleMaker<Stick> onClose={() => setDraw(false)} onMade={s => { setDraw(false); setMade(s); setItems(x => [s, ...x.filter(y => y.id !== s.id)]); }} /> : null}
    {said ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{said}</Text> : null}
  </View>;
}

/** Under the choices of a new chat poll: a picture for each. */
export function PollPics({ options, pics, onChange, onError }: { options: string[]; pics: Record<string, string>; onChange: (p: Record<string, string>) => void; onError: (m: string) => void }) {
  const on = useSwitch('chatPollPics'); const [busy, setBusy] = useState<string | null>(null); const [near, setNear] = useState<Record<string, string>>({}); const now = useRef(pics); now.current = pics;
  if (!on || options.length < 2) return null;
  const add = async (o: string) => { if (busy) return; const me = scope(); if (pics[o]) { const { [o]: _, ...rest } = pics; onChange(rest); return; }
    try { const f = await pickMedia('gallery', 'images'); if (!f) return; setBusy(o); const up = await uploadMedia(f.uri, f.mime, f.name); if (same(me)) { setNear(x => ({ ...x, [o]: f.uri })); onChange({ ...now.current, [o]: up.url }); } } catch (e: any) { if (same(me)) onError(e.message); } finally { setBusy(null); } };
  return <View style={{ marginVertical: S.sm }}><Text style={ct.small}>{$t('app.screens.SocialMore.poll_pics', "Pictures for the choices (optional)")}</Text>
    <ScrollView horizontal keyboardShouldPersistTaps="handled" showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingTop: S.xs }}>{options.slice(0, 6).map((o, i) => <Pressable key={`${o}${i}`} onPress={() => { add(o); }} accessibilityRole="button" accessibilityLabel={(pics[o] ? $t('app.screens.SocialMore.pic_off', "Remove the picture of {c}") : $t('app.screens.SocialMore.pic_add', "Add a picture to {c}")).replace('{c}', o)} style={{ width: 76, alignItems: 'center' }}>
      <View style={{ width: 64, height: 64, borderRadius: R.md, overflow: 'hidden', backgroundColor: CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}>{pics[o] && near[o] ? <Image source={{ uri: near[o] }} style={{ width: 64, height: 64 }} /> : <Icon name={busy === o ? 'clock' : 'plus'} size={20} color={CC.teal} />}</View>
      <Text style={ct.tiny} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{o}</Text></Pressable>)}</ScrollView></View>;
}
export const PollPic = ({ url, label }: { url: string; label: string }) => <Image source={{ uri: abs(url) }} style={{ width: 52, height: 52, borderRadius: R.sm, backgroundColor: CC.line }} accessibilityLabel={label} />;
