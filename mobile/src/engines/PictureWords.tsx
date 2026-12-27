// Pictures in words (features.pictureWords, OFF; owner yes 26 Dec 2026): photos without a description get a sentence from what is measured in them (server: picture_words.py), in the language of the one who reads. A screen reader says it;
// whoever wants can have it under each photo. It never says who or what is in a photo, and it says so. The person who posted writes better words here, or wants none.
import { withParams } from '../components/RouteGuard';
import React, { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { call } from '../lib/api';
import { t as $t, shownLang, useConfig, useSwitch } from '../lib/config';
import { describeLine, type Seen } from '../lib/describeLine';
import { ALT_MAX } from '../lib/imageAlt';
import { mediaUri } from '../lib/mediaUri';
import { photosOf, setSay, wordsFor } from '../lib/pictureFacts';
import { picture } from '../lib/picture';
import { Btn, Card, Chip, Field, ToggleRow } from '../components/UI';
import { Note, Page, useDo, useRead, wrap } from '../ideas/kit';
import { C, S, T } from '../theme/tokens';
import { useChoice } from './choice';
import { useKept } from './keep';

const K = 'app.engines.PictureWords.', ANY: string[] = [], yes = (v: unknown) => v === true;
/** Mounted once in App: gives lib/pictureFacts the sentence in the person's language, when the admin has it on for that language (else English). Draws nothing. */
export function PictureWordsHost() { return useSwitch('pictureWords') ? <Host /> : null; }
function Host() { const langs = useChoice('wordsLanguages', ANY), lang = useConfig(s => shownLang(s.cfg)); useEffect(() => { const own = !langs.length || langs.includes(lang); setSay((s: Seen) => describeLine(s, null, own ? $t : (_: string, f: string) => f, 240)); return () => setSay(null); }, [langs, lang]); return null; }

/** Look & accessibility: the words under each photo, for people who see little or save data. */
export function PictureWordsCard() { return useSwitch('pictureWords') ? <Mine /> : null; }
function Mine() { const [under, put] = useKept<boolean>('picwords', false, yes); return <Card style={{ marginTop: 12 }}><Text accessibilityRole="header" style={T.h3}>{$t(K + 'title', 'Pictures in words')}</Text><Text style={[T.small, { marginVertical: 6 }]}>{$t(K + 'why', 'A screen reader says what a photo looks like: its colours, its light and the words in it. It never says who is in it.')}</Text><ToggleRow value={under} onChange={v => { put(v); near.forEach(f => f(v)); }} label={$t(K + 'under', 'Also show the words under photos')} /></Card>; }
const near = new Set<(v: boolean) => void>();

/** Under the photo of a post. */
export function WordsUnder({ post }: { post: any }) { return useSwitch('pictureWords') && post?.pictures ? <Under post={post} /> : null; }
function Under({ post }: { post: any }) {
  const nav = useNavigation<any>(), [kept] = useKept<boolean>('picwords', false, yes), [now, setNow] = useState<boolean | null>(null); useEffect(() => { near.add(setNow); return () => { near.delete(setNow); }; }, []);
  if (!(now ?? kept)) return null; const l = photosOf(post).map(x => x.alt || wordsFor(x.fact)).filter(Boolean); if (!l.length) return null;
  return <Pressable accessibilityRole="button" accessibilityHint={$t(K + 'open_h', 'Opens the words of this post')} onPress={() => nav.navigate('PictureWords', { id: post.id })} style={{ marginTop: S.xs, paddingVertical: 4 }}>{l.slice(0, 3).map((x, i) => <Text key={i} style={T.small}>{l.length > 1 ? `${i + 1}. ` : ''}{x}</Text>)}</Pressable>;
}

type Item = { id: string; url: string; alt: string | null; seen: Seen | null; state: string; said: boolean };
function PictureWordsPage({ route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('pictureWords'), read = useRead<{ items: Item[]; off: boolean; mine: boolean }>(on && id ? `/posts/${encodeURIComponent(id)}/picture-words` : null), { d, setD } = read, { run, busy, toast, show } = useDo(), [own, setOwn] = useState<Record<string, string>>({});
  const put = (body: object, ok: string) => run(async () => { setD(await call('PUT', `/posts/${encodeURIComponent(id)}/picture-words`, body)); setOwn({}); show(ok); });
  const wrong = (x: Item, why: 'wrong' | 'hurts') => run(async () => { await call('POST', `/posts/${encodeURIComponent(id)}/picture-words/wrong`, { id: x.id, why }); setD({ ...d!, items: d!.items.map(y => (y.id === x.id ? { ...y, said: true } : y)) }); show($t(K + 'thanks', 'Thank you. Staff look at it.')); });
  return <Page title={$t(K + 'title', 'Pictures in words')} sub={$t(K + 'sub', 'For people who don’t see the photo')} read={read} toast={toast}>{d ? <>
    {d.items.map((x, i) => { const auto = wordsFor({ seen: x.seen ?? undefined }), mine = own[x.id] ?? x.alt ?? ''; return <Card key={x.id} style={{ gap: S.sm }}><View style={{ flexDirection: 'row', gap: S.md }}><Image source={{ uri: picture(mediaUri(x.url) ?? x.url, 96) }} style={{ width: 84, height: 84, borderRadius: 16, backgroundColor: C.track }} accessibilityLabel={x.alt || auto || undefined} /><View style={{ flex: 1, gap: 4 }}><Text style={T.small}>{x.alt ? (d.mine ? $t(K + 'yours', 'Your words') : $t(K + 'theirs', 'Words of the person who posted')) : $t(K + 'auto', 'Words by themselves')}</Text><Text style={T.body}>{x.alt || auto || (d.off ? $t(K + 'none_off', 'No automatic words for this post.') : x.state === 'flag' ? $t(K + 'checking', 'Staff are looking at the words.') : $t(K + 'none', 'No words yet.'))}</Text></View></View>
      {d.mine ? <><Field label={`${$t('app.components.AltTexts.picture', 'Picture')} ${i + 1}`} value={mine} onChangeText={v => setOwn(o => ({ ...o, [x.id]: v }))} maxLength={ALT_MAX} multiline placeholder={$t(K + 'ph', 'What would you tell a friend on the phone?')} />{auto && !mine ? <Chip icon="copy" label={$t(K + 'begin', 'Begin with the automatic words')} onPress={() => setOwn(o => ({ ...o, [x.id]: auto.slice(0, ALT_MAX) }))} /> : null}</>
        : auto && !x.alt ? x.said ? <Note>{$t(K + 'said', 'You said that these words are wrong.')}</Note> : <View style={wrap}><Chip icon="flag" label={$t(K + 'wrong', 'The words are wrong')} onPress={() => void wrong(x, 'wrong')} /><Chip icon="flag" label={$t(K + 'hurts', 'The words hurt')} onPress={() => void wrong(x, 'hurts')} /></View> : null}</Card>; })}
    {d.mine && Object.keys(own).length ? <Btn title={$t(K + 'save', 'Save my words')} disabled={busy} onPress={() => void put({ alts: Object.entries(own).map(([k, alt]) => ({ id: k, alt })) }, $t(K + 'saved', 'Saved'))} /> : null}
    {d.mine ? <Card><ToggleRow value={!d.off} onChange={v => void put({ off: !v }, v ? $t(K + 'on_now', 'Photos without your words get automatic ones.') : $t(K + 'off_now', 'This post has no automatic words.'))} label={$t(K + 'auto_on', 'Automatic words for this post')} /></Card> : null}
    <Note>{$t(K + 'how', 'The automatic words only name what can be measured: shape, light, colours and writing. They can be wrong.')}</Note></> : null}</Page>;
}
export const PictureWords = withParams(PictureWordsPage, ['id'], 'Pictures in words');
