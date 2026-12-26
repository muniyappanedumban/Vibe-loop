// May be edited (features.editedSigns, OFF; owner yes 26 Dec 2026): a calm label under a photo whose own file says that a photo app or a machine made it, and a hidden mark for one's own photos. Server: edited_signs.py.
// A hint, never a verdict: the person who posted can ask staff to look. The admin sets the words of the label, which signs count, where it shows, and whether the hidden mark is offered.
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime } from '../lib/locale';
import { photosOf, signsOf, type Sign } from '../lib/pictureFacts';
import { Btn, Card, Field, ToggleRow } from '../components/UI';
import { Icon } from '../components/Icon';
import { Head, Note, Page, useDo, useRead } from '../ideas/kit';
import { C, S, T } from '../theme/tokens';
import { useChoice } from './choice';

const K = 'app.engines.EditedSigns.';
const why = (s: Sign): string => ({ tool: $t(K + 'tool', 'The file says that a photo app saved it last.'), made: $t(K + 'made', 'The file itself says that a computer program made it.'), mark: $t(K + 'mark', 'It carries the hidden mark of another account on LoopVib.') })[s];
/** Under the photo of a post. */
export function SignNote({ post }: { post: any }) { const on = useSwitch('editedSigns'); return on && post?.pictures ? <Line post={post} /> : null; }
function Line({ post }: { post: any }) {
  const words = useChoice<string>('signsWords', '').trim(), l = signsOf(post), [open, setOpen] = useState(false), [ask, setAsk] = useState<string | null>(null), { run, busy, toast, show } = useDo(); if (!l.length) return null;
  const mine = post.by === 'me' || post.mine, x = photosOf(post).find(p => p.fact?.edited?.length), name = words || $t(K + 'label', 'May be edited');
  return <View style={{ marginTop: S.xs, alignItems: 'flex-start' }}><Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} accessibilityLabel={name} accessibilityHint={$t(K + 'hint', 'Says why')} hitSlop={8} onPress={() => setOpen(!open)} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, borderRadius: 14, paddingHorizontal: 10, paddingVertical: 5, backgroundColor: C.track }}><Icon name="wand" size={13} color={C.inkSoft} /><Text style={[T.small, { color: C.inkSoft, fontWeight: '700' }]}>{name}</Text></Pressable>
    {open ? <Card style={{ marginTop: S.xs, gap: S.sm, alignSelf: 'stretch' }}>{l.map(s => <Text key={s} style={T.body}>{why(s)}</Text>)}<Text style={T.small}>{$t(K + 'calm', 'Most people change light or colour a little. This says nothing about why.')}</Text>
      {mine && x ? x.fact?.asked ? <Note>{$t(K + 'asked', 'Staff are looking at it.')}</Note> : ask === null ? <Btn small kind="ghost" title={$t(K + 'no', 'That is not right')} onPress={() => setAsk('')} style={{ alignSelf: 'flex-start' }} /> : <><Field label={$t(K + 'tell', 'Tell staff what is wrong')} value={ask} onChangeText={setAsk} maxLength={300} multiline /><Btn small title={$t(K + 'send', 'Ask staff to look')} disabled={busy || ask.trim().length < 5} onPress={() => run(async () => { await call('POST', `/media/${x.id}/signs/ask`, { why: ask.trim() }); setAsk(null); show($t(K + 'sent', 'Sent. You hear from us.')); })} /></> : null}</Card> : null}{toast}</View>;
}
/** One's own hidden mark, and photos that came back from other accounts. */
export function EditedSigns() {
  const on = useSwitch('editedSigns'), read = useRead<{ mark: boolean; can: boolean; found: { id: string; at: number }[] }>(on ? '/me/picture-signs' : null), { d, setD } = read, { run, toast } = useDo();
  return <Page title={$t(K + 'title', 'My photos and copies')} sub={$t(K + 'sub', 'A hidden mark, and what a label means')} read={read} toast={toast}>{d ? <>
    {d.can ? <Card style={{ gap: S.sm }}><ToggleRow value={d.mark} onChange={v => void run(async () => { setD(await call('PUT', '/me/picture-signs', { mark: v })); })} label={$t(K + 'own', 'Put a hidden mark into my photos')} /><Text style={T.body}>{$t(K + 'own_w', 'Nobody sees it. When somebody else puts the same photo on LoopVib, it is noticed. It works for photos you upload from now on.')}</Text><Note>{$t(K + 'own_n', 'It stays when a photo is made smaller or saved again. Cutting much of it away takes it off.')}</Note></Card> : null}
    {d.can && d.found.length ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'found', 'Your photos came back {n} times').replace('{n}', String(d.found.length))}</Head>{d.found.slice(0, 10).map(f => <Text key={f.id} style={T.small}>{$t(K + 'found_at', 'Uploaded by another account, {t}').replace('{t}', dateTime(f.at))}</Text>)}<Note>{$t(K + 'found_n', 'If one is used without your yes, open the post and report it.')}</Note></Card> : null}
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'what', 'What the label means')}</Head>{(['tool', 'made', 'mark'] as Sign[]).map(s => <Text key={s} style={T.body}>{why(s)}</Text>)}<Note>{$t(K + 'hint_only', 'It is a hint, not a verdict. The notes in the file are read once and then taken out, as with every photo.')}</Note></Card></> : null}</Page>;
}
