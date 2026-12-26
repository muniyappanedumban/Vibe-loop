// Words for a festival from RAJI's own writer (features.festivalMaker, OFF; server festival_more.make): a post, a carousel, a reel, subtitles or hashtags. A draft in a box the person changes, copies or shares. Nothing is posted by itself.
import React, { useState } from 'react';
import { Share, Text, View } from 'react-native';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { S, T } from '../theme/tokens';
import { Btn, Chip, Field } from './UI';
const K = 'app.components.FestivalMake.';
type Draft = { kind: string; text: string; note: string; /** what is not as they asked: it is English, or without a greeting */ left?: string };
const KINDS = () => [['post', $t(K + 'post', 'Post')], ['carousel', $t(K + 'carousel', 'Carousel')], ['reel', $t(K + 'reel', 'Video script')], ['subtitles', $t(K + 'subtitles', 'Subtitles')], ['hashtags', $t(K + 'hashtags', 'Hashtags')]] as const;
export function FestivalMake({ id }: { id: string }) {
  const [open, setOpen] = useState(false), [kind, setKind] = useState('post'), [about, setAbout] = useState(''), [d, setD] = useState<Draft | null>(null), [err, setErr] = useState(''), [busy, setBusy] = useState(false);
  if (!open) return <Btn small kind="ghost" icon="spark" title={$t(K + 'open', 'Write with RAJI')} onPress={() => setOpen(true)} style={{ alignSelf: 'flex-start' }} />;
  const write = async () => { setBusy(true); setErr(''); try { setD(await call<Draft>('POST', '/me/festivals/make', { id, kind, about })); } catch (e: any) { setErr(e?.message ?? $t(K + 'not_done', 'That did not work. Try again.')); } finally { setBusy(false); } };
  return <View style={{ gap: S.sm, alignSelf: 'stretch' }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{KINDS().map(([k, n]) => <Chip key={k} label={n} active={k === kind} onPress={() => setKind(k)} />)}</View>
    <Field label={$t(K + 'about', 'Anything to add? For example what you do on this day')} value={about} onChangeText={setAbout} maxLength={400} multiline />
    <Btn small disabled={busy} title={$t(K + 'write', 'Write a draft')} onPress={write} />{err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
    {d ? <><Field label={$t(K + 'draft', 'Your draft')} value={d.text} onChangeText={v => setD({ ...d, text: v })} multiline maxLength={4000} />{d.left ? <Text style={T.small}>{d.left === 'lang' ? $t(K + 'left_lang', 'RAJI could not write in your language just now, so this is English.') : $t(K + 'left_greeting', 'It has no greeting: nobody has approved one in this language yet. Add your own.')}</Text> : null}<Text style={T.small}>{$t(K + 'note', 'A draft. Nothing is posted until you post it.')}</Text><Btn small kind="ghost" icon="send" title={$t(K + 'share', 'Copy or share')} onPress={() => { Share.share({ message: d.text }).catch(() => {}); }} /></> : null}</View>;
}
