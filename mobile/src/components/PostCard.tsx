// Post card (owner, 17 Dec 2026; server switch postCards, OFF): the page part of the Story maker that puts a post, or new words and up to 4 pictures,
// on a card in 9 looks and posts it as a story. The name, handle and mark come from the server; another person's words can't be changed here.
import { madeFrom } from '../lib/mineMark';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field } from './UI';
import { DesignSheet, SheetRef } from './DesignSheet';
import { FilterChoice } from './MagicFilters';
import { MediaTray } from './MediaTray';
import { asFile, shotOf } from './Story3D';
import { call, online } from '../lib/api';
import { blinkAudience } from '../lib/blinkAudience';
import { t as $t, useFeature } from '../lib/config';
import { date } from '../lib/locale';
import { useMediaTray } from '../lib/media';
import { CARD, CARD_PICS, CARD_PX, CARD_WORDS, CardLook, WORD_STYLES, Who, WordStyle, cardOps, looksFor, styleFor } from '../lib/postCard';
import { savePng } from '../lib/savePng';
import { showUrl } from '../lib/showUrl';
import { uploadMedia } from '../lib/uploads';
import { useSocial } from '../store/useSocial';

const K = 'app.components.PostCard.';
const LOOK: Record<CardLook, () => string> = { clean: () => $t('app.components.PostCard.l_clean', 'Clean'), dark: () => $t('app.components.PostCard.l_dark', 'Dark'), glass: () => $t('app.components.PostCard.l_glass', 'Glass'), quote: () => $t('app.components.PostCard.l_quote', 'Big quote'),
  photo: () => $t('app.components.PostCard.l_photo', 'Photo first'), side: () => $t('app.components.PostCard.l_side', 'Side by side'), chat: () => $t('app.components.PostCard.l_chat', 'Chat bubble'), then: () => $t('app.components.PostCard.l_then', 'Before and now'), words: () => $t('app.components.PostCard.l_words', 'Words on the photo') };
const STYLE: Record<WordStyle, () => string> = { shadow: () => $t('app.components.PostCard.s_shadow', 'Shadow'), glow: () => $t('app.components.PostCard.s_glow', 'Glow'), label: () => $t('app.components.PostCard.s_label', 'Label'), stacked: () => $t('app.components.PostCard.s_stacked', 'Stacked') };
type Person = { name: string; handle: string; mark: boolean; photo: string | null };
type Carried = Person & { id: string; mine: boolean; text: string; at: number; pictures: string[] };
const row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm, marginBottom: S.md };
const newId = () => `card_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
/** A picture of ours as a file on this device, so the saved card can't miss it. */
const here = async (u?: string | null): Promise<string | null> => { const full = showUrl(u); return full ? (await shotOf(full, 0, 0)).uri : null; };

export function PostCard({ start, show, navigation }: { start?: { of?: string } | null; show: (m: string, k?: 'ok' | 'err') => void; navigation: any }) {
  const [me, setMe] = useState<(Person & { file: string | null }) | null>(null); const [of, setOf] = useState<string | null>(start?.of ?? null);
  const [post, setPost] = useState<(Carried & { face: string | null; files: string[] }) | null>(null); const [err, setErr] = useState('');
  const [words, setWords] = useState(''); const [look, setLook] = useState<CardLook>('clean'); const [who, setWho] = useState<'public' | 'circle'>('public'); const [busy, setBusy] = useState(''); const [pick, setPick] = useState(false);
  const tray = useMediaTray(CARD_PICS); const sheet = useRef<SheetRef>(null); const id = useRef(newId()); const posts = useSocial(s => s.posts);
  useEffect(() => { call<Person>('GET', '/sparks/cards/me').then(async p => setMe({ ...p, file: await here(p.photo).catch(() => null) })).catch(e => setErr(e?.message ?? '')); }, []);
  useEffect(() => { setPost(null); if (!of) return; let live = true;
    call<Carried>('GET', `/sparks/cards/${of}`).then(async p => { const face = await here(p.photo).catch(() => null), files = await Promise.all(p.pictures.map(here)); if (live) { setErr(''); setPost({ ...p, face, files: files.filter((x): x is string => !!x) }); } })
      .catch(e => { if (live) { setErr(e?.message ?? ''); setOf(null); } }); return () => { live = false; }; }, [of]);
  const own = tray.items.filter(i => i.file.kind === 'image').map(i => i.file.uri); const alone = !!post && !words.trim() && !own.length;      // nothing added: the card is the post itself, under its author's name
  // The filter goes on the pictures only, and only on one's own (the server's rule): always from the original, so another choice starts clean.
  const [filter, setFilter] = useState<string | null>(null), [style, setStyle] = useState<WordStyle | null>(null), [done, setDone] = useState<Record<string, string>>({}); const sent = useRef<Record<string, string>>({});
  const sources = own.length ? own.map((uri, i) => ({ uri, url: undefined as string | undefined, file: tray.items.filter(x => x.file.kind === 'image')[i].file })) : post?.mine && alone ? post.files.map((uri, i) => ({ uri, url: post.pictures[i] as string | undefined, file: null })) : [];
  const key = (uri: string) => `${filter}|${uri}`, shownAs = (uri: string) => (filter && done[key(uri)]) || uri, waiting = !!filter && sources.some(x => !done[key(x.uri)]);
  useEffect(() => { if (!filter) return; let live = true; (async () => { for (const x of sources) { if (done[key(x.uri)]) continue;
    const url = x.url ?? (sent.current[x.uri] ??= (await uploadMedia(x.uri, x.file?.mime || 'image/jpeg', x.file?.name || 'photo.jpg')).url); const r = await call<{ url: string; view?: Record<string, string> }>('POST', '/media/magic', { url, filter }, 60000);
    const file = await here(r.view?.[r.url] ?? r.url);      /* view: {plain link: the link that opens} */ if (!live) return; if (file) setDone(d => ({ ...d, [key(x.uri)]: file })); } })().catch(e => { if (live) { setFilter(null); show(e?.message ?? $t(K + 'no_filter', 'That filter could not be used. Please try again.'), 'err'); } }); return () => { live = false; }; }, [filter, sources.map(x => x.uri).join('|')]);   // eslint-disable-line react-hooks/exhaustive-deps
  const made = useMemo(() => {
    if (!me || (of && !post)) return null; const files: string[] = []; const put = (u?: string | null) => (u ? files.push(u) - 1 : undefined);
    const person = (p: Person, f: string | null): Who => ({ name: p.name, handle: p.handle, mark: p.mark, photo: put(f) });
    if (post && alone) return { files, in: { who: person(post, post.face), words: post.text, pics: post.files.map(u => put(shownAs(u))!), date: date(post.at), quote: null } };
    const w = person(me, me.file), pics = own.map(u => put(shownAs(u))!);
    return { files, in: { who: w, words, pics, quote: post ? { who: person(post, post.face), words: post.text, date: date(post.at), pic: put(post.files[0]) } : null } };
  }, [me, of, post, words, own.join('|'), alone, filter, done]);   // eslint-disable-line react-hooks/exhaustive-deps
  const looks = made ? looksFor(made.in) : []; const now = looks.includes(look) ? look : 'clean';
  const ops = made ? cardOps(now, { ...made.in, before: $t(K + 'before', 'Before'), now: $t(K + 'now', 'Now'), style: style ?? styleFor(filter) }) : []; const empty = waiting || !made || (!made.in.words.trim() && !made.in.pics.length);
  const png = async () => (await sheet.current!.png(CARD_PX.width, CARD_PX.height)).replace(/\s/g, '');
  const run = async (what: 'save' | 'post') => { if (busy || empty) return; setBusy(what);
    try {
      const b64 = await png();
      if (what === 'save') { if (await savePng(b64, 'post-card')) show($t(K + 'saved', 'Picture saved')); return; }
      const up = await uploadMedia(madeFrom(await asFile(b64, 'png', 'image/png'), ...(made?.files ?? [])), 'image/png', 'post-card.png');
      const sp = await call<any>('POST', '/sparks', { id: id.current, text: '', hue: 225, mediaUrl: up.url, hours: 24, ...(post ? { cardOf: post.id } : {}), ...blinkAudience(who) }); id.current = newId();
      useSocial.setState(s => ({ sparks: [sp, ...s.sparks.filter(x => x.id !== sp.id)] })); show($t(K + 'posted', 'Your story is up for 24 hours.')); setTimeout(() => navigation.goBack(), 900);
    } catch (e: any) { show(e?.message ?? $t(K + 'not_posted', 'Not posted. Please try again.'), 'err'); } finally { setBusy(''); } };
  const mine = posts.filter(p => p.by === 'me' && (p as any).audience === 'public' && !(p as any).scheduled && (p.text ?? '').trim()).slice(0, 8);
  return <View>
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'why', 'Your name, photo and mark come from your profile. Our name and logo are on every card.')}</Text>
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{err}</Text> : null}
    {post ? <Card style={{ marginBottom: S.md }}><Text style={T.small}>{post.mine ? $t(K + 'carries_mine', 'This card shows your post') : $t(K + 'carries', "This card shows {name}'s post. The words stay as they are.").replace('{name}', post.name)}</Text>
      {post.text ? <Text style={[T.body, { marginTop: 4 }]} numberOfLines={2}>{post.text}</Text> : null}
      <Btn small kind="ghost" icon="close" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'without', 'Make a card without it')} onPress={() => setOf(null)} /></Card> : null}
    <Field label={$t(K + 'words', 'Your words')} value={words} onChangeText={setWords} multiline numberOfLines={3} maxLength={CARD_WORDS} />
    <MediaTray tray={tray} allow="images" editable={false} onError={m => show(m, 'err')} />{sources.length ? <FilterChoice value={filter} busy={!!filter && waiting} onPick={f => { setFilter(f); setStyle(null); }} /> : null}
    {!post && mine.length ? <View style={{ marginTop: S.sm }}><Btn small kind="ghost" icon="text" style={{ alignSelf: 'flex-start' }} title={$t(K + 'quote', 'Add an earlier post of mine')} onPress={() => setPick(!pick)} />
      {pick ? <View style={[row, { marginTop: S.sm }]}>{mine.map(p => <Chip key={p.id} label={Array.from(p.text.trim()).slice(0, 34).join('')} onPress={() => { setPick(false); setOf(p.id); }} />)}</View> : null}</View> : null}
    <Text style={[T.small, { marginTop: S.md, marginBottom: 6 }]}>{$t(K + 'look', 'Look')}</Text>
    <View style={row} accessibilityRole="radiogroup">{looks.map(l => <Chip key={l} label={LOOK[l]()} active={l === now} onPress={() => setLook(l)} />)}</View>
    {now === 'words' && !empty ? <><Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'style', 'Word style')}</Text><View style={row} accessibilityRole="radiogroup">{WORD_STYLES.map(x => <Chip key={x} label={STYLE[x]()} active={x === (style ?? styleFor(filter))} onPress={() => setStyle(x)} />)}</View></> : null}
    {empty ? <Text style={[T.small, { marginBottom: S.md }]}>{waiting ? $t(K + 'making', 'Putting the filter on…') : $t(K + 'empty', 'Write something or add a picture to see your card.')}</Text>
      : <View style={{ alignItems: 'center', marginBottom: S.md }}><View accessible accessibilityRole="image" accessibilityLabel={`${made!.in.who.name}. ${made!.in.words}`} style={{ borderRadius: 20, overflow: 'hidden', borderWidth: 1, borderColor: C.line }}><DesignSheet ref={sheet} ops={ops} w={CARD.w} h={CARD.h} shown={270} photos={made!.files} /></View></View>}
    <View style={row}><Chip label={$t(K + 'everyone', 'Everyone')} active={who === 'public'} onPress={() => setWho('public')} /><Chip label={$t(K + 'close', 'Close friends')} active={who === 'circle'} onPress={() => setWho('circle')} /></View>
    <View style={row}><Btn icon="send" title={busy === 'post' ? '…' : $t(K + 'post', 'Post to my story')} disabled={!!busy || empty || !online()} onPress={() => run('post')} />
      <Btn kind="ghost" icon="download" title={busy === 'save' ? '…' : $t(K + 'save', 'Save the picture')} disabled={!!busy || empty} onPress={() => run('save')} /></View>
  </View>;
}

/** On a post's page: "Share to story". Shown only when the server lets this person put this post on a card. */
export function ShareToStory({ p, navigation }: { p: { id: string }; navigation: any }) {
  const on = useFeature('postCards'); const [can, setCan] = useState(false);
  useEffect(() => { setCan(false); if (on && online()) call('GET', `/sparks/cards/${p.id}`).then(() => setCan(true)).catch(() => {}); }, [on, p.id]);
  return on && can ? <Btn small kind="ghost" icon="spark" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'share', 'Share to story')} onPress={() => navigation.navigate('StoryMaker', { card: { of: p.id } })} /> : null;
}
