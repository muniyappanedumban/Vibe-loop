import type { IconName } from '../components/Icon';
import { SmallPic } from '../components/SmallPic';
import { ListLoading, EmptyNote } from '../components/ListStates';
// R155: posts people answer (HelpLoop, LoopMarket, FindBack, ReuseLoop). Server: loop_posts.py. Each module has its own switch with a Hush and a Glow side, all OFF.
import { t as $t, useConfig } from '../lib/config';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, Row, Screen, Segmented, useToast } from '../components/UI';
import { pickMedia } from '../chat/media';
import { chat as store } from '../chat/useChat';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { onEvent } from '../lib/realtime';
import { uploadMedia } from '../lib/uploads';
import { CheckedByUs, TeacherDoor } from '../components/TeacherCheck';
import { AlertCard, SESSION_MODULES } from './LoopSessions';
import { mediaUri } from '../lib/mediaUri';
import { num } from '../lib/locale';

type Side = 'hush' | 'glow'; type U = { id: string; name: string; handle: string; teacherChecked?: boolean };
type Line = { id: string; module: string; side: Side; type: string; typeName: string; kind: string | null; title: string; area: string; price: number | null; photo: string | null; status: 'review' | 'open' | 'agreed' | 'done' | 'closed'; isOwner?: boolean };
type Post = Line & { about: string; quotes: boolean; talks: boolean; options?: string[]; discussion?: boolean; votes?: number[] | null; owner: U; my: { status: string; text: string; amount: number | null; confirmed: boolean } | null; matches?: Line[]; replies?: { user: U; text: string; amount: number | null; status: string; confirmed: boolean }[] };
type Options = { name: string; sides: Side[]; types: Record<string, string>; kinds: Record<string, string>; adult: boolean; photos: boolean; reviewed: boolean; mayPublish: boolean; alerts?: boolean; alert?: string | null };
type List = { items: Line[]; next: string | null };

const K = 'app.screens.LoopPosts.';
const Photo = ({ url, h = 220, label }: { url: string; h?: number; label: string }) => <SmallPic uri={mediaUri(url)!} side={h} style={{ height: h, borderRadius: 14, backgroundColor: C.line, marginBottom: 10 }} resizeMode="cover" accessibilityLabel={label} />;
export const POST_MODULES: Record<string, string> = { helpLoop: 'HelpLoop', loopMarket: 'LoopMarket', findBack: 'FindBack', reuseLoop: 'ReuseLoop', loopServices: 'Loop Services', localLoop: 'LocalLoop', decisionHub: 'DecisionHub', splitNow: 'SplitNow', approveFlow: 'ApproveFlow' };
const GLOW_ONLY = ['lifeSync', 'splitNow', 'approveFlow'];      // their Hush side is in the chat (LoopChat.tsx)
const VOTES = 'decisionHub';
const inr = (n: number) => `₹${num(n, 3)}`;
const statusName = (s: Line['status']) => ({ review: $t(K + 'review', 'Waiting for approval'), open: $t(K + 'open', 'Open'), agreed: $t(K + 'agreed', 'Agreed'), done: $t(K + 'done', 'Done'), closed: $t(K + 'closed', 'Closed') })[s];
const line = (p: Line) => [p.typeName, p.kind, p.area, p.price ? inr(p.price) : '', p.status === 'open' ? '' : statusName(p.status)].filter(Boolean).join(' · ');

/** The modules the admin has switched on in this section, for Glow Extras and Hush Extras; nothing at all otherwise. */
/** Each module row gets its own icon so the list reads at a glance. */
const MODULE_ICON: Record<string, IconName> = { skillSwap: 'spark', companionMatch: 'users', eventPulse: 'calendar', focusRooms: 'clock', learnLive: 'book', volunteerNow: 'heart', shiftConnect: 'compass', liveCart: 'shop', tripCircles: 'pin', lifeSync: 'loops', helpLoop: 'bulb', loopMarket: 'cash', findBack: 'search', reuseLoop: 'archive', loopServices: 'gear', localLoop: 'globe', decisionHub: 'chart', splitNow: 'wallet', approveFlow: 'check', queueLive: 'live', safeCircle: 'shield' };
export function ModuleLinks({ navigation, side }: { navigation: any; side: Side }) {
  const f = useConfig(s => s.cfg.features); const on = (m: string) => f[m] === true && f[`${side}.${m}`] === true && !(side === 'hush' && GLOW_ONLY.includes(m));
  const rows = [...Object.entries(SESSION_MODULES).map(([m, n]) => [m, n, 'LoopSessions'] as const), ...Object.entries(POST_MODULES).map(([m, n]) => [m, n, 'LoopPosts'] as const), ['queueLive', 'QueueLive', 'QueueLines'] as const, ...(side === 'hush' ? [['safeCircle', 'SafeCircle', 'SafeCircle'] as const] : [])].filter(([m]) => on(m));
  return rows.length ? <Card style={{ marginBottom: S.md }}>{rows.map(([m, n, r]) => <Row key={m} icon={MODULE_ICON[m] ?? (r === 'LoopPosts' ? 'bulb' : 'calendar')} title={n} onPress={() => navigation.navigate(r, { module: m })} />)}</Card> : null;
}

function useRun(after: () => void) {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<unknown>, said?: string) => { if (busy) return; setBusy(true); try { await f(); if (said) show(said); after(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return { toast, busy, run };
}
const Failed = ({ err, retry }: { err: string; retry: () => void }) => <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'try_again', 'Try again')} onPress={retry} style={{ marginTop: 10 }} /></Card>;
const Pick = ({ of, value, set }: { of: Record<string, string>; value: string; set: (k: string) => void }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{Object.entries(of).map(([k, n]) => <Chip key={k} label={n} active={value === k} onPress={() => set(k)} />)}</View>;

export function LoopPosts({ navigation, route }: any) {
  const module: string = route?.params?.module ?? 'helpLoop';
  const [o, setO] = useState<Options | null>(null); const [err, setErr] = useState(''); const [side, setSide] = useState<Side | null>(null); const [view, setView] = useState<'open' | 'mine'>('open');
  const [type, setType] = useState(''); const [q, setQ] = useState(''); const [find, setFind] = useState(''); const [d, setD] = useState<List | null>(null); const [form, setForm] = useState(false);
  const at: Side | null = side ?? o?.sides[o.sides.length - 1] ?? null;
  const path = `/loop-posts?module=${module}&side=${at}&view=${view}${type ? `&type=${type}` : ''}${find ? `&q=${encodeURIComponent(find)}` : ''}`;
  const turn = useRef(0);      // only the newest answer counts: a late one belongs to another tab
  const load = useCallback(() => {
    const n = ++turn.current; const now = <X,>(g: (x: X) => void) => (x: X) => { if (n === turn.current) g(x); }; const bad = now((e: any) => setErr(e.message));
    setErr(''); call<Options>('GET', `/loop-posts/options?module=${module}${side ? `&side=${side}` : ''}`).then(now(setO)).catch(bad);
    if (at) call<List>('GET', path).then(now(setD)).catch(bad);
  }, [module, side, at, path]);
  useFocusEffect(load);
  const { toast, busy, run } = useRun(load);
  const more = async () => { const n = turn.current; if (!d?.next || busy) return; const r = await call<List>('GET', `${path}&before=${encodeURIComponent(d.next)}`).catch(() => null); if (r && n === turn.current) setD({ items: [...d.items, ...r.items], next: r.next }); };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={o?.name ?? POST_MODULES[module] ?? ''} />
    {err ? <Failed err={err} retry={load} /> : !o || !at ? <ListLoading style={{ marginTop: 30 }} /> : <>
      {o.sides.length > 1 ? <Segmented options={o.sides.map(k => ({ key: k, label: k === 'hush' ? 'Hush' : 'Glow' }))} value={at} onChange={k => { setD(null); setForm(false); setSide(k); }} style={{ marginBottom: S.md }} /> : null}
      <Text style={[T.small, { marginBottom: S.md }]}>{at === 'hush' ? $t(K + 'hush_note', 'Private. Only people you share it with can see it.') : $t(K + 'glow_note', 'Public. Anyone here can reply.')}</Text>
      {!o.adult ? <Card><Text style={T.body}>{$t(K + 'adults', 'This is for people aged 18 and over. Add your date of birth in your profile first.')}</Text></Card>
        : at === 'glow' && !o.mayPublish ? <Text style={T.small}>{$t(K + 'verified', 'Only verified people can publish here.')}</Text>
        : form ? <NewPost module={module} side={at} o={o} busy={busy} run={run} done={(p: Post) => { setForm(false); navigation.navigate('LoopPost', { id: p.id }); }} close={() => setForm(false)} />
        : <Btn title={$t(K + 'new', 'New post')} icon="plus" onPress={() => setForm(true)} />}
      <View style={{ height: S.md }} />
      {at === 'glow' ? <Pick of={{ open: $t(K + 'find', 'Find'), mine: $t(K + 'mine', 'Mine') }} value={view} set={k => { setD(null); setView(k as 'open' | 'mine'); }} /> : null}
      {view === 'open' || at === 'hush' ? <><Pick of={{ '': $t(K + 'all', 'All'), ...o.types }} value={type} set={k => { setD(null); setType(k); }} />
        <Field value={q} onChangeText={setQ} onSubmitEditing={() => setFind(q.trim())} returnKeyType="search" maxLength={60} placeholder={$t(K + 'search', 'Search by word or area')} /></> : null}
      {!d ? <ListLoading /> : !d.items.length ? <EmptyNote text={$t(K + 'none', 'Nothing here right now.')} />
        : <Card>{d.items.map(p => <Row key={p.id} icon="bulb" title={p.title} sub={line(p)} onPress={() => navigation.navigate('LoopPost', { id: p.id })} />)}</Card>}
      {d?.next ? <Btn small kind="ghost" title={$t(K + 'more', 'Show more')} onPress={more} style={{ marginTop: S.md }} /> : null}
      {module === 'loopServices' && o.adult ? <TeacherDoor navigation={navigation} /> : null}
      {at === 'glow' && o.adult ? <AlertCard module={module} o={o} reload={load} /> : null}
    </>}
  </Screen>{toast}</View>;
}

function NewPost({ module, side, o, busy, run, done, close }: { module: string; side: Side; o: Options; busy: boolean; run: (f: () => Promise<unknown>, said?: string) => void; done: (p: Post) => void; close: () => void }) {
  const [f, setF] = useState({ type: Object.keys(o.types)[0], kind: Object.keys(o.kinds)[0] ?? '', title: '', about: '', area: '', price: '', share: '', options: '', photo: null as string | null });
  const set = (k: keyof typeof f) => (v: string) => setF(x => ({ ...x, [k]: v })); const vote = module === VOTES; const answers = f.options.split('\n').filter(x => x.trim()); const sells = module === 'loopMarket' && f.type === 'sell';
  if (!f.kind) return <Text style={T.small}>{$t(K + 'no_kind', 'Nothing can be posted here right now.')}</Text>;
  const photo = () => run(async () => { const p = await pickMedia('gallery', 'images'); if (p) { const m = await uploadMedia(p.uri, p.mime, p.name); setF(x => ({ ...x, photo: m.url })); } });
  const save = () => run(async () => done(await call<Post>('POST', '/loop-posts', { module, side, type: f.type, kind: f.kind, title: f.title.trim(), about: f.about.trim(), area: f.area.trim(), options: vote ? answers : [], price: sells ? Number(f.price) || 0 : null,
    photo: side === 'glow' && f.kind !== 'papers' ? f.photo : null, share: side === 'hush' ? f.share.split(/[\s,]+/).filter(Boolean) : [] })), side === 'glow' && o.reviewed ? $t(K + 'sent', 'Sent for approval') : $t(K + 'posted', 'Posted'));
  return <Card>
    <Pick of={o.types} value={f.type} set={set('type')} /><Pick of={o.kinds} value={f.kind} set={set('kind')} />
    <Field label={$t(K + 'title', 'Title')} value={f.title} onChangeText={set('title')} maxLength={80} />
    <Field label={$t(K + 'about', 'Details (optional)')} value={f.about} onChangeText={set('about')} maxLength={600} multiline />
    {vote ? <Field label={$t(K + 'answers', 'Answers, one per line')} value={f.options} onChangeText={set('options')} maxLength={800} multiline /> : null}
    <Field label={vote ? $t(K + 'area_opt', 'Area (optional)') : $t(K + 'area', 'Area (not your address)')} value={f.area} onChangeText={set('area')} maxLength={60} />
    {sells ? <Field label={$t(K + 'price', 'Price in rupees')} value={f.price} onChangeText={v => set('price')(v.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={8} /> : null}
    {side === 'hush' ? <Field label={$t(K + 'share', 'Share with')} value={f.share} onChangeText={set('share')} placeholder="@name, @name" autoCapitalize="none" maxLength={1000} />
      : f.kind === 'papers' ? <Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'no_papers', 'Documents can’t have a photo. It would show somebody’s details.')}</Text> : o.photos ? <Btn small kind="ghost" icon="camera" title={f.photo ? $t(K + 'photo_change', 'Change photo') : $t(K + 'photo_add', 'Add a photo (optional)')} disabled={busy} onPress={photo} style={{ marginBottom: S.md }} /> : null}
    {f.photo && side === 'glow' && f.kind !== 'papers' ? <Photo url={f.photo} label={f.title} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
      <Btn small title={$t(K + 'post', 'Post')} disabled={busy || f.title.trim().length < 3 || (vote ? answers.length < 2 : f.area.trim().length < 2) || (sells && !Number(f.price)) || (side === 'hush' && !f.share.trim())} onPress={save} />
      <Btn small kind="ghost" title={$t(K + 'close_form', 'Close')} onPress={close} /></View>
  </Card>;
}

type Said = { id: string; user: U; text: string; mine: boolean; canDelete: boolean };
/** Under a poll, where the admin has switched discussion on. Nobody's vote is in it. */
function Discussion({ id, open, navigation }: { id: string; open: boolean; navigation: any }) {
  const url = `/loop-posts/${encodeURIComponent(id)}/comments`; const [d, setD] = useState<Said[] | null>(null); const [err, setErr] = useState(''); const [text, setText] = useState('');
  const load = useCallback(() => { setErr(''); call<{ items: Said[] }>('GET', url).then(x => setD(x.items)).catch(e => setErr(e.message)); }, [url]);
  useEffect(load, [load]); const { toast, busy, run } = useRun(load);
  return <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'discussion', 'Discussion')}</Text>
    {err ? <Failed err={err} retry={load} /> : !d ? <ListLoading /> : d.map(x => <View key={x.id} style={{ marginBottom: 12 }}>
      <Text style={T.small}>{x.user.name} ({x.user.handle})</Text><Text style={T.body}>{x.text}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 4 }}>
        {x.canDelete ? <Btn small kind="ghost" title={$t(K + 'delete', 'Delete')} disabled={busy} onPress={() => run(() => call('DELETE', `/loop-posts/comments/${x.id}`))} /> : null}
        {x.mine ? null : <Btn small kind="ghost" title={$t(K + 'report', 'Report')} icon="flag" onPress={() => navigation.navigate('SpeakUp', { target: { type: 'loop_talk', id: x.id } })} />}</View></View>)}
    {d && !d.length ? <Text style={[T.small, { marginBottom: 8 }]}>{$t(K + 'quiet', 'Nobody has said anything yet.')}</Text> : null}
    {open ? <><Field label={$t(K + 'say', 'Your comment')} value={text} onChangeText={setText} maxLength={300} multiline />
      <Btn small title={$t(K + 'send', 'Send')} disabled={busy || !text.trim()} onPress={() => run(async () => { await call('POST', url, { text: text.trim() }); setText(''); })} /></> : null}{toast}</Card>;
}

export function LoopPost({ navigation, route }: any) {
  const id: string = String(route?.params?.id ?? ''); const [p, setP] = useState<Post | null>(null); const [err, setErr] = useState(''); const [text, setText] = useState(''); const [amount, setAmount] = useState('');
  const load = useCallback(() => { setErr(''); call<Post>('GET', `/loop-posts/${encodeURIComponent(id)}`).then(setP).catch(e => { setP(null); setErr(e.message); }); }, [id]);
  useFocusEffect(load);
  useEffect(() => { const off = onEvent('loop.post', (e: any) => { if (e?.id === id) load(); }); return () => { off(); }; }, [id, load]);
  const { toast, busy, run } = useRun(load); const post = (path: string, body: object = {}) => call<any>('POST', `/loop-posts/${encodeURIComponent(id)}/${path}`, body);
  const sure = async (title: string, f: () => Promise<unknown>, said: string) => { if (await confirm({ title, ok: $t(K + 'yes', 'Yes'), cancel: $t(K + 'no', 'No'), destructive: true })) run(f, said); };
  const chat = (uid: string) => run(async () => { const c = await store.newConv([uid], undefined, p!.side); navigation.navigate('ChatRoom', { id: c.id }); });
  if (!p) return <Screen><Header title="" />{err ? <Failed err={err} retry={load} /> : <ListLoading style={{ marginTop: 30 }} />}</Screen>;
  const active = p.status === 'open' || p.status === 'agreed'; const replied = p.my && p.my.status !== 'shared';
  const vouch = p.isOwner ? p.replies?.find(r => r.status === 'chosen' && r.confirmed)?.user : p.my?.status === 'chosen' && p.my.confirmed ? p.owner : undefined;      // both said it's done
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={p.title} sub={statusName(p.status)} />
    <Card>{p.photo ? <Photo url={p.photo} h={280} label={p.title} /> : null}
      <Text style={T.body}>{line(p)}</Text><Text style={[T.small, { marginTop: 4 }]}>{p.isOwner ? $t(K + 'yours', 'Your post') : `${p.owner.name} (${p.owner.handle})`}</Text>
      {p.about ? <Text style={[T.body, { marginTop: 10 }]}>{p.about}</Text> : null}
      {p.price ? <Text style={[T.small, { marginTop: 10 }]}>{$t(K + 'pay', 'LoopVib doesn’t take or hold this payment. Check the item before you pay.')}</Text> : null}
      {p.isOwner && (active || p.status === 'review') ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
        {p.status === 'agreed' ? <><Btn small title={$t(K + 'complete', 'Mark as done')} disabled={busy} onPress={() => run(() => post('complete'), $t(K + 'done', 'Done'))} />
          <Btn small kind="ghost" title={$t(K + 'reopen', 'Choose somebody else')} disabled={busy} onPress={() => run(() => post('reopen'))} /></> : null}
        <Btn small kind="danger" title={$t(K + 'close', 'Close post')} disabled={busy} onPress={() => sure($t(K + 'close_q', 'Close this post?'), () => post('close'), $t(K + 'closed', 'Closed'))} /></View> : null}
    </Card>
    {p.options ? <Card style={{ marginTop: S.md }}>{p.options.map((x, i) => p.votes
      ? <Row key={x} icon={p.my?.text === x ? 'check' : 'chart'} title={x} right={<Text style={T.body}>{p.votes![i]}</Text>} />
      : <Btn key={x} kind="ghost" title={x} disabled={busy || p.status !== 'open' || p.isOwner || !!replied} onPress={() => run(() => post('reply', { text: x }))} style={{ marginBottom: 8 }} />)}
      <Text style={T.small}>{$t(K + 'secret', 'Nobody sees who voted for what.')}{p.votes === null ? ` ${$t(K + 'few', 'Results appear after 3 votes.')}` : ''}</Text></Card> : null}
    {p.discussion && p.status !== 'review' ? <Discussion id={p.id} open={p.status === 'open'} navigation={navigation} /> : null}
    {!p.isOwner && !replied && !p.options && p.status === 'open' ? <Card style={{ marginTop: S.md }}>
      <Field label={$t(K + 'reply', 'Your reply')} value={text} onChangeText={setText} maxLength={300} multiline />
      {p.quotes ? <Text style={[T.small, { marginBottom: 8 }]}>{$t(K + 'pros', 'Only verified professionals and organisations can answer.')}</Text> : null}
      {p.price || p.quotes ? <Field label={p.quotes ? $t(K + 'quote', 'Your price in rupees') : $t(K + 'offer', 'Your offer in rupees (optional)')} value={amount} onChangeText={v => setAmount(v.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={8} /> : null}
      <Btn title={$t(K + 'send', 'Send')} disabled={busy || text.trim().length < 2 || (p.quotes && !Number(amount))} onPress={() => run(() => post('reply', { text: text.trim(), amount: Number(amount) || null }), $t(K + 'replied', 'Reply sent'))} /></Card> : null}
    {replied && active && !p.options ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{p.my!.text}</Text><Text style={[T.small, { marginTop: 4 }]}>{p.my!.status === 'chosen' ? $t(K + 'chosen', 'You were chosen') : p.my!.status === 'passed' ? $t(K + 'passed', 'Somebody else was asked') : $t(K + 'waiting', 'The owner has not answered yet')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
        {p.my!.status === 'chosen' ? <><Btn small title={$t(K + 'chat', 'Open chat')} icon="comment" disabled={busy} onPress={() => chat(p.owner.id)} />
          {p.my!.confirmed ? null : <Btn small kind="ghost" title={$t(K + 'confirm', 'It’s done')} disabled={busy} onPress={() => run(() => post('confirm'))} />}</> : null}
        <Btn small kind="ghost" title={$t(K + 'take_back', 'Take back')} disabled={busy} onPress={() => sure($t(K + 'take_back_q', 'Take back your reply?'), async () => { await call('DELETE', `/loop-posts/${encodeURIComponent(id)}/reply`); navigation.goBack(); }, $t(K + 'taken_back', 'Taken back'))} /></View></Card> : null}
    {p.status === 'done' && vouch ? <Card style={{ marginTop: S.md }}><Row icon="users" title={$t(K + 'vouch', 'Say how it went')} sub={`${vouch.name} (${vouch.handle})`} onPress={() => navigation.navigate('CreatorProfile', { id: vouch.id })} /></Card> : null}
    {p.replies?.length ? <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'replies', 'Replies')}</Text>{p.replies.map(r => <View key={r.user.id} style={{ marginBottom: 12 }}>
      <Text style={T.body}>{r.user.name} ({r.user.handle}){r.amount ? ` · ${inr(r.amount)}` : ''}</Text><CheckedByUs of={r.user} /><Text style={T.small}>{r.text}</Text>
      {r.status === 'chosen' && r.confirmed ? <Text style={T.small}>{$t(K + 'says_done', 'Says it’s done')}</Text> : null}
      {p.talks ? <Btn small title={$t(K + 'chat', 'Open chat')} icon="comment" disabled={busy} onPress={() => chat(r.user.id)} style={{ marginTop: 6 }} /> : p.status === 'open' && r.status === 'sent' ? <Btn small title={$t(K + 'choose', 'Choose')} disabled={busy} onPress={() => run(() => post('choose', { userId: r.user.id }))} style={{ marginTop: 6 }} />
        : r.status === 'chosen' && p.status === 'agreed' ? <Btn small title={$t(K + 'chat', 'Open chat')} icon="comment" disabled={busy} onPress={() => chat(r.user.id)} style={{ marginTop: 6 }} /> : null}
      {r.text ? <Btn small kind="ghost" title={$t(K + 'report', 'Report')} icon="flag" onPress={() => navigation.navigate('SpeakUp', { target: { type: 'loop_reply', id: `${p.id}:${r.user.id}` } })} style={{ marginTop: 6 }} /> : null}</View>)}</Card> : null}
    {p.matches?.length ? <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t(K + 'matches', 'These could match')}</Text>{p.matches.map(m => <Row key={m.id} icon="bulb" title={m.title} sub={line(m)} onPress={() => navigation.push('LoopPost', { id: m.id })} />)}</Card> : null}
    {!p.isOwner ? <Btn small kind="ghost" title={$t(K + 'report', 'Report')} icon="flag" onPress={() => navigation.navigate('SpeakUp', { target: { type: 'loop_post', id: p.id } })} style={{ marginTop: S.md }} /> : null}
  </Screen>{toast}</View>;
}
