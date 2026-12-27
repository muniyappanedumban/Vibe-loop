// Owner 16 Dec ("OK all", the 16 parts page), the Glow side: tell me when a person posts, friends' photos on my post, recently deleted, videos that go on by themselves, find a story viewer, and one page for the new parts.
// Every switch is OFF and each person may switch each off. Server: more_glow.py; plain rules: lib/moreParts.ts.
import { vfs, vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Image, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { confirm } from '../lib/dialog';
import { loadConfig, t as $t, useConfig, useSwitch } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { findSeen, handsFreeChoices, quizMark, type OpenedLink, type QuizPoll, type Seen, type SeenTab, unseenCount, newestAt } from '../lib/moreParts';
import { markWhatsNewSeen, whatsNewSeen } from '../lib/firstTime';
import { NewPill } from '../components/Tip';
import { StatusPanel } from '../components/SystemStates';
import { date as fmtDate } from '../lib/locale';
import { forgetLink, forgetLinks, openedLinks } from '../lib/linksOpened';
import { openLinkSafely } from '../lib/linkSafety';
import { when } from '../chat/ui';
import { BubbleMoji } from '../chat/BubbleMojiView';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, Toggle, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { OffNote } from '../components/OffNote';

type Show = (m: string, k?: 'ok' | 'err') => void;
const abs = (u: string) => (u.startsWith('/') ? useSession.getState().apiUrl + u : u);
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t('app.screens.MoreParts.off', 'This isn’t available right now.')} of={of} /></Screen>;
const wrapRow = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;

// ---- tell me when a person posts ----
type Al = { kinds: string[]; when: 'now' | 'day' | 'week' };
const kinds = () => [['post', $t('app.screens.MoreParts.posts', 'Posts')], ['video', $t('app.screens.MoreParts.videos', 'Videos')], ['story', $t('app.screens.MoreParts.stories', 'Stories')], ['live', $t('app.screens.MoreParts.live', 'Live')]] as const;
const whens = () => [['now', $t('app.screens.MoreParts.at_once', 'At once')], ['day', $t('app.screens.MoreParts.once_a_day', 'Once a day')], ['week', $t('app.screens.MoreParts.once_a_week', 'Once a week')]] as const;
export const alertLine = (a: Al): string => (a.kinds.length ? `${kinds().filter(k => a.kinds.includes(k[0])).map(k => k[1]).join(', ')} · ${whens().find(w => w[0] === a.when)?.[1]}` : $t('app.screens.MoreParts.alerts_none', 'Not telling you'));
function AlertPick({ uid, v, done, show }: { uid: string; v: Al; done: (a: Al) => void; show: Show }) {
  const [busy, setBusy] = useState(false);
  const put = (a: Al) => { if (busy) return; setBusy(true); call<Al>('PUT', `/people/${encodeURIComponent(uid)}/post-alerts`, a).then(done).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return <View style={{ gap: S.sm, paddingVertical: S.sm }}><View style={wrapRow}>{kinds().map(([k, l]) => <Chip key={k} label={l} active={v.kinds.includes(k)} onPress={() => put({ ...v, kinds: v.kinds.includes(k) ? v.kinds.filter(x => x !== k) : [...v.kinds, k] })} />)}</View>
    {v.kinds.length ? <View style={wrapRow}>{whens().map(([k, l]) => <Chip key={k} label={l} active={v.when === k} onPress={() => put({ ...v, when: k })} />)}</View> : null}
    <Text style={T.small}>{$t('app.screens.MoreParts.alerts_why', 'They are not told. You only hear about what you may see.')}</Text></View>;
}
/** In the menu of someone's page. */
export function PostAlertRow({ uid, show }: { uid: string; show: Show }) {
  const on = useSwitch('postAlerts'); const [v, setV] = useState<Al | null>(null); const [open, setOpen] = useState(false);
  useEffect(() => { if (!on || !online()) return; let live = true; setV(null); call<Al>('GET', `/people/${encodeURIComponent(uid)}/post-alerts`).then(r => { if (live) setV(r); }).catch(() => {}); return () => { live = false; }; }, [on, uid]);
  if (!on || !v) return null;
  return <><Row icon="bell" title={$t('app.screens.MoreParts.tell_me', 'Tell me when they post')} sub={alertLine(v)} onPress={() => setOpen(!open)} />{open ? <AlertPick uid={uid} v={v} done={setV} show={show} /> : null}</>;
}
export function PostAlerts({ navigation }: any) {
  const on = useSwitch('postAlerts'); const { toast, show } = useToast(); const [items, setItems] = useState<({ user: { id: string; name: string; handle: string } } & Al)[] | null>(null); const [err, setErr] = useState<string | null>(null); const [open, setOpen] = useState<string | null>(null);
  const title = $t('app.screens.MoreParts.alerts', 'People I hear about');
  const load = useCallback(() => { if (!on || !online()) return; const me = scope(); setErr(null); call<any>('GET', '/me/post-alerts').then(r => { if (same(me)) setItems(r.items); }).catch(e => { if (same(me)) setErr(e.message); }); }, [on]); useEffect(load, [load]);
  if (!on) return <Off title={title} of={['postAlerts']} />;
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t('app.screens.MoreParts.alerts_sub', 'A notice when these people post')} />
    <LoadState loading={!items && !err} err={err} onRetry={load} offline={!online()} empty={items && !items.length ? $t('app.screens.MoreParts.alerts_empty', 'Nobody yet. Open someone’s page, tap the menu, then “Tell me when they post”.') : null} />
    {items?.length ? <Card>{items.map(x => <View key={x.user.id}><Row icon="user" title={x.user.name} sub={alertLine(x)} onPress={() => setOpen(open === x.user.id ? null : x.user.id)} />
      {open === x.user.id ? <><AlertPick uid={x.user.id} v={x} show={show} done={a => setItems(l => (l ?? []).map(y => (y.user.id === x.user.id ? { ...y, ...a } : y)))} /><Btn small kind="ghost" title={$t('app.screens.MoreParts.open_page', 'Open their page')} onPress={() => navigation.navigate('CreatorProfile', { id: x.user.id })} /></> : null}</View>)}</Card> : null}
  </Screen>{toast}</View>;
}

// ---- friends add a photo to my post ----
type Pic = { id: string; url: string; state: 'in' | 'waiting'; mine: boolean; by: { id: string; name: string; handle: string } };
export function FriendPhotos({ postId, show }: { postId: string; show: Show }) {
  const on = useSwitch('friendPhotos'); const [v, setV] = useState<{ open: boolean; author: boolean; canAdd: boolean; items: Pic[] } | null>(null); const [busy, setBusy] = useState(false);
  const url = `/posts/${encodeURIComponent(postId)}/friend-photos`;
  const load = useCallback(() => { if (!on || !online()) return; const me = scope(); call<any>('GET', url).then(r => { if (same(me)) setV(r); }).catch(() => {}); }, [on, url]); useEffect(() => { setV(null); load(); }, [load]);
  if (!on || !v || (!v.author && !v.canAdd && !v.items.length)) return null;
  const run = async (f: () => Promise<any>, said?: string) => { if (busy) return; setBusy(true); try { if (await f() !== false && said) show(said); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const add = () => run(async () => { const f = await pickMedia('gallery', 'images'); if (!f) return false; const up = await uploadMedia(f.uri, f.mime, f.name); await call('POST', url, { url: up.url }); }, $t('app.screens.MoreParts.pic_sent', 'Sent. It shows when they say yes.'));
  return <Card style={{ marginVertical: S.sm }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Icon name="image" size={20} color={C.violet} /><View style={{ flex: 1 }}><Text style={T.h3}>{$t('app.screens.MoreParts.pics', 'Photos from friends')}</Text>
      {v.author ? <Text style={T.small}>{$t('app.screens.MoreParts.pics_sub', 'Friends may add a photo. You say yes to each one.')}</Text> : null}</View>
      {v.author ? <Toggle value={v.open} onChange={x => run(() => call('PUT', url, { on: x }))} label={$t('app.screens.MoreParts.pics_open', 'Let friends add photos')} /> : null}</View>
    {v.items.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingTop: S.sm }}>{v.items.map(p => <View key={p.id} style={{ width: 128 }}>
      <Image source={{ uri: abs(p.url) }} style={{ width: 128, height: 128, borderRadius: R.md, opacity: p.state === 'waiting' ? 0.6 : 1 }} accessibilityLabel={$t('app.screens.MoreParts.pic_by', 'Photo by {name}').replace('{name}', p.by.name)} /><Text style={T.small} numberOfLines={2}>{p.mine ? $t('app.screens.MoreParts.you', 'You') : p.by.name}{p.state === 'waiting' ? ` · ${$t('app.screens.MoreParts.waiting', 'waiting')}` : ''}</Text>
      {v.author && p.state === 'waiting' ? <Btn small title={$t('app.screens.MoreParts.add', 'Add')} disabled={busy} onPress={() => run(() => call('POST', `${url}/${p.id}/answer`, { yes: true }))} /> : null}
      {v.author || p.mine ? <Btn small kind="ghost" title={$t('app.screens.MoreParts.remove', 'Remove')} disabled={busy} onPress={() => run(() => (p.state === 'waiting' && v.author ? call('POST', `${url}/${p.id}/answer`, { yes: false }) : call('DELETE', `${url}/${p.id}`)))} /> : null}</View>)}</ScrollView> : null}
    {v.canAdd ? <Btn small kind="ghost" icon="plus" title={busy ? $t('app.screens.MoreParts.wait', 'One moment…') : $t('app.screens.MoreParts.add_pic', 'Add my photo')} disabled={busy} onPress={add} style={{ marginTop: S.sm }} /> : null}</Card>;
}

// ---- recently deleted ----
type Gone = { id: string; text: string; mediaUrl: string | null; mediaKind: string | null; deletedAt: number; daysLeft: number };
export function DeletedRow({ navigation }: any) { const on = useSwitch('deletedPosts'); return on ? <Row icon="trash" tint={C.violet} title={$t('app.screens.MoreParts.deleted', 'Recently deleted')} sub={$t('app.screens.MoreParts.deleted_row', 'Put a post back, or delete it for good')} onPress={() => navigation.navigate('DeletedPosts')} /> : null; }
export function DeletedPosts() {
  const on = useSwitch('deletedPosts'); const { toast, show } = useToast(); const [v, setV] = useState<{ items: Gone[]; days: number } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const title = $t('app.screens.MoreParts.deleted', 'Recently deleted');
  const load = useCallback(() => { if (!on || !online()) return; const me = scope(); setErr(null); call<any>('GET', '/me/deleted-posts').then(r => { if (same(me)) setV(r); }).catch(e => { if (same(me)) setErr(e.message); }); }, [on]); useEffect(load, [load]);
  if (!on) return <Off title={title} of={['deletedPosts']} />;
  const run = (f: Promise<any>, said: string) => { setBusy(true); f.then(() => { show(said); load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const forGood = async (ids?: string[]) => { if (busy || !(await confirm({ title: ids ? $t('app.screens.MoreParts.for_good_one', 'Delete this post for good?') : $t('app.screens.MoreParts.for_good_all', 'Delete all of them for good?'), message: $t('app.screens.MoreParts.for_good_why', 'You can’t get it back after this.'), ok: $t('app.screens.MoreParts.for_good', 'Delete for good') }))) return; run(call('POST', '/me/deleted-posts/empty', ids ? { ids } : {}), $t('app.screens.MoreParts.gone', 'Deleted for good')); };
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={v ? $t('app.screens.MoreParts.deleted_sub', 'Only you see this. Each post stays {n} days.').replace('{n}', String(v.days)) : undefined} />
    <LoadState loading={!v && !err} err={err} onRetry={load} offline={!online()} empty={v && !v.items.length ? $t('app.screens.MoreParts.deleted_empty', 'Nothing here. A post you delete waits here first.') : null} />
    {v?.items.map(p => <Card key={p.id} style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', gap: S.md }}>
      {p.mediaUrl && p.mediaKind !== 'video' ? <Image source={{ uri: abs(p.mediaUrl) }} style={{ width: 64, height: 64, borderRadius: R.md }} accessibilityIgnoresInvertColors /> : <View style={{ width: 64, height: 64, borderRadius: R.md, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name={p.mediaKind === 'video' ? 'play' : 'comment'} size={24} color={C.violet} /></View>}
      <View style={{ flex: 1 }}><Text style={T.body} numberOfLines={2}>{p.text || (p.mediaKind === 'video' ? $t('app.screens.MoreParts.a_video', 'Video') : $t('app.screens.MoreParts.a_photo', 'Photo'))}</Text><Text style={T.small}>{(p.daysLeft === 1 ? $t('app.screens.MoreParts.day_left', '1 day left') : $t('app.screens.MoreParts.days_left', '{n} days left').replace('{n}', String(p.daysLeft)))}</Text></View></View>
      <View style={[wrapRow, { marginTop: S.sm }]}><Btn small title={$t('app.screens.MoreParts.put_back', 'Put back')} disabled={busy} onPress={() => run(call('POST', `/posts/${p.id}/put-back`), $t('app.screens.MoreParts.is_back', 'It is back on your page'))} /><Btn small kind="ghost" title={$t('app.screens.MoreParts.for_good', 'Delete for good')} disabled={busy} onPress={() => forGood([p.id])} /></View></Card>)}
    {v && v.items.length > 1 ? <Btn kind="ghost" title={$t('app.screens.MoreParts.empty_all', 'Delete all for good')} disabled={busy} onPress={() => forGood()} style={{ marginTop: S.sm }} /> : null}
  </Screen>{toast}</View>;
}

// ---- videos that go on by themselves ----
/** Until when the videos go on by themselves, for this time on the page only; leaving the app ends it. */
export function useHandsFree(): { offered: boolean; until: number | null; start: (min: number) => void; stop: () => void } {
  const offered = useSwitch('handsFreeVideos'); const [until, setUntil] = useState<number | null>(null);
  useEffect(() => { if (until === null) return; const t = setTimeout(() => setUntil(null), Math.max(0, until - Date.now())); const s = AppState.addEventListener('change', x => { if (x === 'background') setUntil(null); }); return () => { clearTimeout(t); s.remove(); }; }, [until]);
  return { offered, until: offered ? until : null, start: m => setUntil(Date.now() + m * 60_000), stop: () => setUntil(null) };
}
/** A small round button at the top right; while it runs it says how many minutes are left. */
export function HandsFreeChip({ hf, top, right = 12 }: { hf: ReturnType<typeof useHandsFree>; top: number; right?: number }) {
  const most = useConfig(c => Number((c.cfg.limits as any)?.handsFreeMin) || 60); const [open, setOpen] = useState(false); const [, tick] = useState(0);
  useEffect(() => { if (!hf.until) return; const t = setInterval(() => tick(n => n + 1), 20_000); return () => clearInterval(t); }, [hf.until]);
  if (!hf.offered) return null;
  const left = hf.until ? Math.max(1, Math.ceil((hf.until - Date.now()) / 60_000)) : 0; const word = (m: number) => $t('app.screens.MoreParts.minutes', '{n} min').replace('{n}', String(m));
  const pill = { minHeight: 44, minWidth: 44, borderRadius: R.pill, paddingHorizontal: left ? S.md : 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, backgroundColor: 'rgba(0,0,0,0.4)' } as const; const ink = { color: '#fff', fontWeight: '700', fontSize: vfs(13) } as const;
  return <View pointerEvents="box-none" style={{ position: 'absolute', top, right, alignItems: 'flex-end', gap: 6 }}>
    <Pressable accessibilityRole="button" accessibilityState={{ expanded: open, selected: !!left }} accessibilityLabel={left ? $t('app.screens.MoreParts.hands_on', 'Videos go on by themselves, {n} minutes left. Tap to stop.').replace('{n}', String(left)) : $t('app.screens.MoreParts.hands', 'Hands-free: the next video starts by itself')} onPress={() => (left ? hf.stop() : setOpen(!open))} style={pill}><Icon name={left ? 'pause' : 'autoplay'} size={left ? 16 : 20} color="#fff" />{left ? <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={ink}>{word(left)}</Text> : null}</Pressable>
    {open && !left ? <View style={{ backgroundColor: 'rgba(0,0,0,0.75)', borderRadius: R.md, padding: S.xs }}><Text style={[ink, { padding: S.sm }]}>{$t('app.screens.MoreParts.hands_free', 'Hands-free')}</Text><Text style={[ink, { paddingHorizontal: S.sm, fontWeight: '600' }]}>{$t('app.screens.MoreParts.stop_after', 'Stop after')}</Text>{handsFreeChoices(most).map(m => <Pressable key={m} accessibilityRole="button" onPress={() => { hf.start(m); setOpen(false); }} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: S.md }}><Text style={ink}>{word(m)}</Text></Pressable>)}</View> : null}</View>;
}

// ---- find a person among who saw my story ----
const looked = new Map<string, number>();      // when I last opened the list of each story, until the app closes
/** The list with a search, three short filters and "hide my stories". `dark`: over a story. */
export function SeenList({ id, list, dark, show }: { id: string; list: Seen[]; dark?: boolean; show: Show }) {
  const [q, setQ] = useState(''); const [tab, setTab] = useState<SeenTab>('all'); const [hid, setHid] = useState<string[]>([]); const last = useRef(looked.get(id) ?? 0); const ink = dark ? '#fff' : C.ink;
  useEffect(() => { looked.set(id, Date.now()); if (online()) call<any>('GET', '/me/story-hidden').then(r => setHid(r.items.map((x: any) => x.id))).catch(() => {}); }, [id]);
  const hide = async (x: Seen) => { const was = hid.includes(x.user.id); if (!was && !(await confirm({ title: $t('app.screens.MoreParts.hide_ask', 'Hide your stories from {name}?').replace('{name}', x.user.name), message: $t('app.screens.MoreParts.hide_why', 'From now on, and the ones that are out. They are not told.'), ok: $t('app.screens.MoreParts.hide', 'Hide') }))) return;
    call(was ? 'DELETE' : 'PUT', `/me/story-hidden/${x.user.id}`).then(() => { setHid(h => (was ? h.filter(i => i !== x.user.id) : [...h, x.user.id])); show(was ? $t('app.screens.MoreParts.shown', 'They see your new stories again') : $t('app.screens.MoreParts.hidden', 'Hidden')); }).catch(e => show(e.message, 'err')); };
  const got = findSeen(list, q, tab, last.current);
  return <View style={{ flexShrink: 1 }}><TextInput value={q} onChangeText={setQ} maxLength={60} placeholder={$t('app.screens.MoreParts.find_person', 'Find a person')} placeholderTextColor={dark ? 'rgba(255,255,255,.75)' : C.inkSoft} accessibilityLabel={$t('app.screens.MoreParts.find_person', 'Find a person')} style={{ minHeight: 44, paddingVertical: 0, borderRadius: 22, borderWidth: 1.5, borderColor: dark ? 'rgba(255,255,255,.6)' : C.line, color: ink, paddingHorizontal: vsp(16) }} />
    <View style={[wrapRow, { marginVertical: S.sm }]}>{([['all', $t('app.screens.MoreParts.everyone', 'Everyone')], ['new', $t('app.screens.MoreParts.new', 'New')], ['replied', $t('app.screens.MoreParts.answered', 'Answered')]] as [SeenTab, string][]).map(([k, l]) => <Pressable key={k} onPress={() => setTab(k)} accessibilityRole="button" accessibilityState={{ selected: tab === k }} hitSlop={6} style={{ minHeight: 34, justifyContent: 'center', borderRadius: R.pill, paddingHorizontal: S.md, borderWidth: 1.5, borderColor: tab === k ? ink : 'transparent', backgroundColor: dark ? 'rgba(255,255,255,.16)' : C.violetSoft }}><Text style={{ color: ink, fontWeight: '700', fontSize: vfs(13) }}>{l}</Text></Pressable>)}</View>
    <ScrollView style={{ flexShrink: 1 }} keyboardShouldPersistTaps="handled">{got.map(x => <View key={x.user.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 44 }}><View style={{ flex: 1 }}><Text style={{ color: ink, fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.user.name}</Text><Text style={{ color: ink, opacity: 0.8, fontSize: vfs(12) }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{[when((x.viewedAt ?? x.at)!), x.replied ? $t('app.screens.MoreParts.answered', 'Answered') : ''].filter(Boolean).join(' · ')}</Text></View>
      {x.moji ? <BubbleMoji id={x.moji} size={26} /> : null}<Pressable onPress={() => hide(x)} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: S.sm }}><Text style={{ color: ink, fontWeight: '700', fontSize: vfs(13) }}>{hid.includes(x.user.id) ? $t('app.screens.MoreParts.show_again', 'Show again') : $t('app.screens.MoreParts.hide', 'Hide')}</Text></Pressable></View>)}
      {!got.length ? <Text style={{ color: ink, paddingVertical: S.sm }}>{$t('app.screens.MoreParts.nobody', 'Nobody here.')}</Text> : null}</ScrollView></View>;
}

// ---- links I opened, on this phone only ----
export function LinksRow({ navigation }: any) { const on = useSwitch('linksOpened'); return on ? <Row icon="link" tint={C.violet} title={$t('app.screens.MoreParts.links', 'Links I opened')} sub={$t('app.screens.MoreParts.links_row', 'The last 30 days, only on this phone')} onPress={() => navigation.navigate('LinksOpened')} /> : null; }
export function LinksOpened() {
  const on = useSwitch('linksOpened'); const [l, setL] = useState<OpenedLink[] | null>(null); const title = $t('app.screens.MoreParts.links', 'Links I opened'); const load = () => { openedLinks().then(setL); }; useEffect(load, []);
  if (!on) return <Off title={title} of={['linksOpened']} />;
  const clear = async () => { if (await confirm({ title: $t('app.screens.MoreParts.links_clear_ask', 'Clear this list?'), message: $t('app.screens.MoreParts.links_clear_why', 'Your browser keeps its own list. This clears only LoopVib’s.'), ok: $t('app.screens.MoreParts.clear', 'Clear') })) forgetLinks().then(load); };
  return <Screen><Header title={title} sub={$t('app.screens.MoreParts.links_sub', 'Kept only on this phone for 30 days. LoopVib’s servers never get this list.')} />
    <LoadState loading={!l} empty={l && !l.length ? $t('app.screens.MoreParts.links_empty', 'No links yet. A link you open from a chat or a post shows here.') : null} />
    {l?.length ? <><Card>{l.map(x => <Row key={x.url} icon="link" title={x.url.replace(/^https?:\/\/(www\.)?/, '').split(/[/?#]/)[0]} sub={`${when(x.at)} · ${x.url.replace(/^https?:\/\//, '').slice(0, 80)}`} onPress={() => openLinkSafely(x.url)} right={<Pressable hitSlop={10} accessibilityRole="button" accessibilityLabel={$t('app.screens.MoreParts.remove', 'Remove')} onPress={() => forgetLink(x.url).then(load)} style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={16} color={C.inkSoft} /></Pressable>} />)}</Card>
      <Btn kind="ghost" title={$t('app.screens.MoreParts.clear_all', 'Clear the list')} onPress={clear} style={{ marginTop: S.md }} /></> : null}</Screen>;
}

// ---- a poll with a right answer ----
/** Under the choices of a new poll, in a chat or on a post: tap the right one and it becomes a quiz. */
export function QuizPick({ options, right, why, onRight, onWhy }: { options: string[]; right: string | null; why: string; onRight: (o: string | null) => void; onWhy: (s: string) => void }) {
  const on = useSwitch('quizPolls'); if (!on || options.length < 2) return null; const has = right !== null && options.includes(right);
  return <View style={{ marginVertical: S.sm }}><Text style={[T.small, { marginBottom: S.xs }]}>{$t('app.screens.MoreParts.quiz_pick', 'Make it a quiz: tap the right answer')}</Text>
    <View style={wrapRow}>{options.map((o, i) => <Chip key={`${o}${i}`} icon={right === o ? 'check' : undefined} label={o} active={right === o} onPress={() => onRight(right === o ? null : o)} />)}</View>
    {has ? <Field label={$t('app.screens.MoreParts.quiz_why', 'Why is it right? (optional)')} value={why} onChangeText={onWhy} maxLength={200} /> : null}</View>;
}
/** Under the choices of a quiz someone sees: what it is, or how they did. Words, not colour alone. */
export function QuizSays({ poll, mine, ink }: { poll: QuizPoll; mine?: boolean; ink: string }) {
  if (!poll.quiz) return null; const got = poll.myVote !== null && poll.right !== undefined;
  return <View style={{ marginTop: S.sm }} accessibilityLiveRegion="polite"><Text style={{ color: ink, fontWeight: '700', fontSize: vfs(13) }}>{got ? (poll.myVote === poll.right ? $t('app.screens.MoreParts.quiz_yes', 'Right!') : $t('app.screens.MoreParts.quiz_no', 'Not this time')) : mine ? $t('app.screens.MoreParts.quiz_mine', 'Your quiz. Others see the answer after they choose.') : $t('app.screens.MoreParts.quiz_ask', 'Quiz: one answer is right. You can choose once.')}</Text>
    {poll.why && (got || mine) ? <Text style={{ color: ink, fontSize: vfs(13), marginTop: 2 }}>{poll.why}</Text> : null}</View>;
}
export const quizWord = (p: QuizPoll, i: number): string => { const m = quizMark(p, i); return m === 'right' ? ` · ${$t('app.screens.MoreParts.the_right_one', 'right answer')}` : m === 'wrong' ? ` · ${$t('app.screens.MoreParts.your_answer', 'your answer')}` : ''; };

// ---- one page for the new parts ----
type Part = { id: string; name: string; line: string; on: boolean; canSwitchOff: boolean; side: string };
/** Where a part is used, so a person can go straight there. */
const GO: Record<string, string> = { allChatFiles: 'AllFiles', postAlerts: 'PostAlerts', deletedPosts: 'DeletedPosts', firstMsgKey: 'HushPrivacy', duoFeed: 'DuoFeed', linksOpened: 'LinksOpened', myDayRings: 'MyDayHabits', myDayGarden: 'MyDayVibe', myDayRoutines: 'MyDayRoutines', myDayFriend: 'MyDayFriend', myDayJars: 'MyDayJars', jarTogether: 'MyDayJars', myDayTimer: 'MyDayTimer', myDayHead: 'MyDayHead', myDayEnergy: 'MyDayEnergy', myDayBrief: 'MyDayBrief', rajiParts: 'RajiAsk', rajiOwnTasks: 'RjiTasks', photoLight: 'PhotoLight', videoColour: 'StudioTools', proCamera: 'MakeCamera', swipeSplit: 'SwipeSplit', moodSplit: 'StudioTools', fileChange: 'StudioTools', birthdayNumber: 'PhotoMaker', sideBySide: 'DesignMaker', reads: 'Reads', boardParts: 'Saved', knownAboutMe: 'KnownAboutMe', commentLink: 'CommentLinks' };
export function NewPartsRow({ navigation }: any) { const on = useSwitch('newParts'); return on ? <Row icon="spark" tint={C.violet} title={$t('app.screens.MoreParts.new_parts', 'New features')} sub={$t('app.screens.MoreParts.new_parts_row', 'Switch each one on or off for yourself')} onPress={() => navigation.navigate('NewParts')} /> : null; }
// ---- UX lane 1 What's new (whatsNew, OFF): the changes staff picked from their announcements, newest first (GET /whats-new).
type Change = { id: string; title: string; body: string; at: number };
/** The row in Settings; NEW while there is a change this person hasn't opened yet. */
export function WhatsNewRow({ navigation }: any) {
  const on = useSwitch('whatsNew'); const who = useSession(s => s.activeId); const [fresh, setFresh] = useState(0);
  useEffect(() => { if (!on || !online()) return; let live = true; Promise.all([call<{ items: Change[] }>('GET', '/whats-new?limit=20'), whatsNewSeen(who)]).then(([r, seen]) => { if (live) setFresh(unseenCount(r.items ?? [], seen)); }).catch(() => {}); return () => { live = false; }; }, [on, who]);
  return on ? <Row icon="spark" tint={C.violet} title={$t('app.screens.MoreParts.whats_new', "What's new")} sub={$t('app.screens.MoreParts.whats_new_row', 'Recent changes in the app')} right={fresh ? <NewPill /> : undefined} onPress={() => { setFresh(0); navigation.navigate('WhatsNew'); }} /> : null;
}
export function WhatsNew() {
  const on = useSwitch('whatsNew'); const who = useSession(s => s.activeId); const title = $t('app.screens.MoreParts.whats_new', "What's new");
  const [items, setItems] = useState<Change[] | null>(null); const [err, setErr] = useState<string | null>(null); const [seen, setSeen] = useState<number | null>(null);
  const load = useCallback(() => { if (!on || !online()) return; const me = scope(); setErr(null);
    Promise.all([call<{ items: Change[] }>('GET', '/whats-new?limit=30'), whatsNewSeen(who)]).then(([r, s0]) => { if (!same(me)) return; const l = r.items ?? []; setSeen(x => x ?? s0); setItems(l); markWhatsNewSeen(who, newestAt(l)); })
      .catch(e => { if (same(me)) setErr(e?.message ?? $t('app.screens.MoreParts.not_loaded', "That didn't load. Try again.")); }); }, [on, who]);
  useEffect(load, [load]);
  if (!on) return <Off title={title} of={['whatsNew']} />;
  return <Screen onRefresh={online() ? async () => load() : undefined}><Header title={title} sub={$t('app.screens.MoreParts.whats_new_sub', 'Recent changes, newest first')} />
    <LoadState loading={!items && !err && online()} err={err} onRetry={load} offline={!online()} empty={items && !items.length ? $t('app.screens.MoreParts.whats_new_empty', 'Nothing new right now. Check back soon.') : null} />
    {(items ?? []).map(x => <Card key={x.id} style={{ marginBottom: S.sm }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Text accessibilityRole="header" style={[T.h3, { flex: 1 }]}>{x.title}</Text>{seen != null && x.at > seen ? <NewPill /> : null}</View>
      <Text style={[T.small, { marginTop: 2 }]}>{fmtDate(x.at)}</Text>
      <Text style={[T.body, { marginTop: 8 }]}>{x.body}</Text>
    </Card>)}
  </Screen>;
}
/** UX lane 1 (linkGone, OFF): a link opened something that was removed, or isn't for this person. */
export function LinkGone({ navigation, route }: any) {
  const on = useSwitch('linkGone'); const st = Number(route?.params?.status) || 404;
  if (!on) return <Off title={$t('app.screens.MoreParts.link', 'Link')} of={['linkGone']} />;
  return <Screen><Header title={$t('app.screens.MoreParts.link', 'Link')} /><Card><StatusPanel status={st === 403 || st === 410 ? st : 404} /></Card>
    <Btn kind="ghost" title={$t('app.screens.MoreParts.go_home', 'Go to the home page')} onPress={() => { try { navigation.navigate('Main'); } catch { navigation.goBack?.(); } }} /></Screen>;
}
export function NewParts({ navigation }: any) {
  const on = useSwitch('newParts'); const { toast, show } = useToast(); const [items, setItems] = useState<Part[] | null>(null); const [err, setErr] = useState<string | null>(null); const title = $t('app.screens.MoreParts.new_parts', 'New features');
  const load = useCallback(() => { if (!on || !online()) return; const me = scope(); setErr(null); call<any>('GET', '/me/new-parts').then(r => { if (same(me)) setItems(r.items); }).catch(e => { if (same(me)) setErr(e.message); }); }, [on]); useEffect(load, [load]);
  if (!on) return <Off title={title} of={['newParts']} />;
  const set = (p: Part, v: boolean) => { const put = (x: boolean) => setItems(l => (l ?? []).map(y => (y.id === p.id ? { ...y, on: x } : y))); put(v); call('PUT', `/me/new-parts/${p.id}`, { on: v }).then(() => { loadConfig().catch(() => {}); }).catch(e => { put(!v); show(e.message, 'err'); }); };
  const part = (side: string, t: string) => { const l = items?.filter(x => x.side === side) ?? []; return l.length ? <Section title={t}><Card>{l.map(p => <Row key={p.id} title={p.name} sub={p.line} onPress={p.on && GO[p.id] ? () => navigation.navigate(GO[p.id]) : undefined} right={p.canSwitchOff ? <Toggle value={p.on} onChange={v => set(p, v)} label={p.name} /> : undefined} />)}</Card></Section> : null; };
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t('app.screens.MoreParts.new_parts_sub', 'What is new for you. Your choice counts on all your phones.')} />
    <LoadState loading={!items && !err} err={err} onRetry={load} offline={!online()} empty={items && !items.length ? $t('app.screens.MoreParts.new_parts_empty', 'Nothing new for you right now.') : null} />
    {part('hush', $t('app.screens.MoreParts.in_hush', 'In Hush'))}{part('glow', $t('app.screens.MoreParts.in_glow', 'In Glow'))}{part('both', $t('app.screens.MoreParts.everywhere', 'Everywhere'))}
    {items ? <Card style={{ marginTop: S.md }}><Row icon="bookmark" title={$t('app.screens.MoreParts.save_together', 'Save together')} sub={$t('app.screens.MoreParts.save_together_sub', 'Share a saved list with friends')} onPress={() => navigation.navigate('Saved')} /></Card> : null}
  </Screen>{toast}</View>;
}
