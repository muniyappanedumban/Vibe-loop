// Where the new features sit inside pages that were there before (ideas26, 26 Dec 2026). Each part asks its own switch and draws nothing while it is off.
import React, { useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { t as $t, LANG_NAMES, useSwitch } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { mediaUri } from '../components/AudioPlayer';
import { CCard, CRow } from '../chat/ui';
import { Btn, Card, Chip, Field } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { chooseDub, useDub } from './dub';
import { Head, Note, useDo, useRead, wrap } from './kit';

const K = 'app.ideas.Hooks.'; const langName = (l: string) => LANG_NAMES[l] || l;

/** A line that opens one of the new pages from the page it belongs to. */
export function PageLink({ sw, route, navigation }: { sw: 'skillPairs' | 'capsulePair'; route: string; navigation: any }) {
  if (!useSwitch(sw)) return null;
  return <Btn small kind="ghost" icon="users" style={{ marginBottom: S.sm }} title={sw === 'skillPairs' ? $t(K + 'pairs', 'See who fits both ways') : $t(K + 'two', 'A capsule for two')} onPress={() => navigation.navigate(route)} />;
}
export function GroupPlanRow({ cid, navigation }: { cid: string; navigation: any }) {
  const on = [useSwitch('chatPlan'), useSwitch('rji')].every(Boolean); if (!on) return null;
  return <CCard style={{ marginBottom: 10 }}><CRow icon="spark" title={$t(K + 'plan', 'Plan with RAJI')} sub={$t(K + 'plan_sub', 'One line makes a plan. Everybody agrees or changes it')} onPress={() => navigation.navigate('GroupPlan', { convId: cid })} /></CCard>;
}
/** The shop's own WhatsApp button on a profile. Only its taps are counted. */
export function WaOnProfile({ id }: { id: string }) {
  const on = useSwitch('waTaps'); const { d } = useRead<{ button: { path: string } | null }>(on && id ? `/users/${encodeURIComponent(id)}/wa-button` : null); const base = useSession(s => s.apiUrl); if (!on || !d?.button) return null; const path = d.button.path;
  return <Btn small kind="ghost" icon="chat" style={{ marginTop: S.sm }} title={$t(K + 'wa', 'Chat on WhatsApp')} onPress={() => { Linking.openURL(base + path).catch(() => {}); }} />;
}

// ---------------------------------------------------------------- on a post: voices and the shop
export function OnPost({ post, mine, navigation, dark }: { post: any; mine: boolean; navigation: any; dark?: boolean }) {
  const dub = useSwitch('dubTracks'), buy = useSwitch('videoBuy'); const video = post.mediaKind === 'video' && !!post.mediaUrl; const sells = (post.canvas?.products ?? []).length > 0;
  if (!online() || !((dub && video) || (buy && sells && !mine))) return null;
  return <View style={{ marginHorizontal: dark ? 0 : 12, marginTop: 8, gap: 8 }}>{dub && video ? <Voices post={post} dark={dark} /> : null}{buy && sells && !mine ? <AskShop post={post} navigation={navigation} dark={dark} /> : null}</View>;
}
function Voices({ post, dark }: { post: any; dark?: boolean }) {
  const { d } = useRead<{ original: { lang: string }; items: { lang: string; url: string }[] }>(`/posts/${post.id}/voices`); const uri = mediaUri(post.mediaUrl); const now = useDub(s => s.by[uri]); const [open, setOpen] = useState(false);
  if (!d?.items.length) return null; const cur = d.items.find(x => x.url === now); const pick = (url: string | null) => { chooseDub(uri, url); setOpen(false); }; const ink = { color: dark ? '#fff' : C.inkSoft };
  return <View style={{ gap: 6 }}><View style={[wrap, { alignItems: 'center' }]}><Chip icon="globe" label={cur ? langName(cur.lang) : $t(K + 'hear', 'Hear it in another language')} active={!!cur} onPress={() => setOpen(!open)} />{cur ? <Chip label={$t(K + 'original', 'Hear the original')} onPress={() => pick(null)} /> : null}</View>
    {cur ? <Text style={[T.small, ink]}>{$t(K + 'translated', 'Translated voice')}</Text> : null}{open ? <View style={wrap}>{d.items.map(x => <Chip key={x.lang} label={langName(x.lang)} active={x === cur} onPress={() => pick(x.url)} />)}</View> : null}</View>;
}
function AskShop({ post, navigation, dark }: { post: any; navigation: any; dark?: boolean }) {
  const [open, setOpen] = useState(false); const [text, setText] = useState(''); const [item, setItem] = useState<string | null>(null); const [conv, setConv] = useState<string | null>(null); const { d } = useRead<{ items: { id: string; title: string }[]; canAsk: boolean; canOrder: boolean }>(open ? `/posts/${post.id}/buy` : null); const { run, busy, toast } = useDo();
  if (!open) return <Chip icon="chat" label={$t(K + 'ask_shop', 'Ask the shop')} onPress={() => setOpen(true)} />;
  return <Card style={{ gap: S.sm }}>{!d ? <Note>{$t(K + 'loading', 'Loading…')}</Note> : !d.canAsk ? <Note>{$t(K + 'cant_ask', 'This shop can’t be asked right now.')}</Note> : conv ? <><Note>{$t(K + 'asked', 'Your question is with the shop. The answer comes in Hush.')}</Note><Btn small kind="ghost" title={$t(K + 'open_chat', 'Open the chat')} onPress={() => navigation.navigate('ChatRoom', { id: conv })} /></>
      : <><View style={wrap}>{d.items.map(x => <Chip key={x.id} label={x.title} active={item === x.id} onPress={() => setItem(item === x.id ? null : x.id)} />)}</View><Field label={$t(K + 'question', 'Your question')} value={text} maxLength={500} onChangeText={setText} />
        <Btn small icon="send" title={$t(K + 'send', 'Send')} disabled={busy || !text.trim()} onPress={() => run(() => call<{ convId: string }>('POST', `/posts/${post.id}/ask-shop`, { text: text.trim(), ...(item ? { productId: item } : {}) }), undefined, r => { setConv(r.convId); setText(''); })} /></>}
    <Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => { setOpen(false); setConv(null); }} />{toast}</Card>;
}

// ---------------------------------------------------------------- the author's side
/** Under a finished dub: after listening, the author shows this voice to viewers, or takes it back. */
export function ShareVoice({ path, lang }: { path: string; lang: string }) {
  const on = useSwitch('dubTracks'); const pid = path.match(/^\/posts\/([^/]+)/)?.[1]; const { run, busy, toast } = useDo(); const [out, setOut] = useState(false); if (!on || !pid || !lang) return null;
  return <View style={{ gap: S.xs }}>{out ? <Btn small kind="ghost" title={$t(K + 'voice_off', 'Hide this voice again')} disabled={busy} onPress={() => run(() => call('DELETE', `/posts/${pid}/voices/${lang}`), undefined, () => setOut(false))} />
    : <Btn small title={$t(K + 'voice_on', 'I listened. Show this voice to viewers')} disabled={busy} onPress={() => run(() => call('PUT', `/posts/${pid}/voices/${lang}`, { checked: true }), undefined, () => setOut(true))} />}<Note>{$t(K + 'voice_note', 'It is always marked “Translated voice”, and the original stays one tap away.')}</Note>{toast}</View>;
}
/** On the edit page of my post: captions checked one by one, and my other apps. */
export function PostIdeas({ post, navigation }: { post: any; navigation: any }) {
  const caps = [useSwitch('captionLangs'), useSwitch('captionCheck')].every(Boolean), cross = useSwitch('crossPost'); if (!post?.id) return null;
  return <>{caps ? <CaptionCheck pid={post.id} /> : null}{cross ? <Btn kind="ghost" icon="globe" style={{ marginTop: S.md }} title={$t(K + 'other_apps', 'Send it to my other apps')} onPress={() => navigation.navigate('CrossPost', { postId: post.id })} /> : null}</>;
}
type Cap = { lang: string; name: string; text: string; checked: boolean; draft: boolean };
function CaptionCheck({ pid }: { pid: string }) {
  const read = useRead<{ items: Cap[]; original: string }>(`/posts/${pid}/captions`); const { run, busy, toast } = useDo(); const [t, setT] = useState<Record<string, string>>({}); const [open, setOpen] = useState<string | null>(null); const d = read.d; if (!d) return read.err ? <Note>{read.err}</Note> : null;
  const put = (x: Cap, ok: boolean) => run(() => call<any>('PUT', `/posts/${pid}/captions/${x.lang}`, { text: t[x.lang] ?? x.text, ok }), undefined, r => { read.setD(r); setOpen(null); });
  return <Card style={{ marginTop: S.md, gap: S.sm }}><Head>{$t(K + 'six', 'One post, six languages')}</Head><Note>{$t(K + 'six_note', 'A language shows only after you checked it. People see the one in their own app language.')}</Note>
    <Btn small kind="ghost" icon="spark" title={$t(K + 'draft', 'Let RAJI draft the empty ones')} disabled={busy || !d.items.some(x => !x.text)} onPress={() => run(() => call<any>('POST', `/posts/${pid}/captions/draft`, { langs: d.items.filter(x => !x.text).map(x => x.lang) }), undefined, read.setD)} />
    {d.items.map(x => <View key={x.lang} style={{ gap: S.xs }}><View style={[wrap, { alignItems: 'center' }]}><Chip label={`${langName(x.lang)}${x.checked ? ` · ${$t(K + 'shown', 'shown')}` : x.draft ? ` · ${$t(K + 'to_check', 'to check')}` : ''}`} active={x.checked} onPress={() => setOpen(open === x.lang ? null : x.lang)} /></View>
      {open === x.lang ? <><Field label={langName(x.lang)} value={t[x.lang] ?? x.text} multiline maxLength={2200} onChangeText={v => setT({ ...t, [x.lang]: v })} /><View style={wrap}><Btn small title={$t(K + 'ok', 'It is right. Show it')} disabled={busy || !(t[x.lang] ?? x.text).trim()} onPress={() => put(x, true)} />{x.checked ? <Btn small kind="ghost" title={$t(K + 'hide', 'Hide it')} disabled={busy} onPress={() => put(x, false)} /> : null}</View></> : x.text ? <Text style={T.small} numberOfLines={2}>{x.text}</Text> : null}</View>)}{toast}</Card>;
}
