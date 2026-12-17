// One paper, three drafts (RAJI page sample 4; server raji_folders.py; features.rajiPaperDrafts, OFF). What RAJI read, put right by the person, becomes a Hush
// message, a Glow post and the words of an ad. Each opens its own page with the words in it; nothing is sent, posted or paid here.
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Btn, Field, ToggleRow } from './UI';
import { Card, Text } from '../screens/rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { hushShown } from '../lib/sides';
import { ideaOf, type PaperFacts } from '../lib/rajiFolders';

const K = 'app.components.RajiPaperDrafts.'; const w = (k: string, en: string) => $t(K + k, en);
type One = 'hush' | 'post' | 'ad'; type Drafts = Partial<Record<One, { text: string; own: boolean }>>;
export function RajiPaperDrafts({ paper, navigation }: { paper: PaperFacts; navigation: any }) {
  const on = useConfig(x => (x.cfg.features as any).rajiPaperDrafts === true), ads = useConfig(x => { const f = x.cfg.features as any; return f.adsManagerApp === true ? 'RjiAds' : f.adPictures === true ? 'AdPictures' : null; });
  const [open, setOpen] = useState(false), [text, setText] = useState(''), [want, setWant] = useState<Record<One, boolean>>({ hush: true, post: true, ad: true }), [d, setD] = useState<Drafts | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState('');
  useEffect(() => { setText(ideaOf(paper)); setD(null); setOpen(false); setErr(''); }, [paper]); if (!on) return null;
  const all: [One, string, string][] = [...(hushShown() ? [['hush', w('hush', 'A message in Hush'), w('hush_go', 'Choose who gets it')] as [One, string, string]] : []), ['post', w('post', 'A post on Glow'), w('post_go', 'Open the post')], ...(ads ? [['ad', w('ad', 'The words of an ad'), w('ad_go', 'Open the ad')] as [One, string, string]] : [])];
  const kinds = all.filter(([k]) => want[k]).map(([k]) => k);
  const make = async () => { if (busy) return; setBusy(true); setErr(''); try { setD((await call<{ drafts: Drafts }>('POST', '/raji/paper/drafts', { text: text.trim(), for: kinds }, 60000)).drafts); } catch (e: any) { setErr(e?.message ?? w('failed', 'That did not work. Please try again.')); } finally { setBusy(false); } };
  const go = (k: One) => { const x = d?.[k]; const words = x?.text.trim(); if (!words) return;
    if (k === 'hush') navigation.navigate('ShareToChat', { type: 'words', id: 'words', title: words }); else if (k === 'ad') navigation.navigate(ads!, ads === 'RjiAds' ? { idea: words } : { text: words });
    else navigation.navigate('Main', { screen: 'Create', params: { mode: 'post', text: words, aiMade: !x!.own } }, { pop: true }); };
  return <Card><Text style={[T.h3, { marginBottom: S.xs }]}>{w('title', 'Use it for something')}</Text><Text style={T.small}>{w('sub', 'A message, a post or an ad from this paper. You see every word first.')}</Text>
    {!open ? <Btn small title={w('start', 'Make drafts')} icon="text" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} onPress={() => setOpen(true)} /> : <>
      <Field label={w('what', 'What it should say. Take out what others should not know.')} value={text} onChangeText={setText} multiline maxLength={1200} />
      {all.map(([k, l]) => <ToggleRow key={k} label={l} value={want[k]} onChange={v => setWant({ ...want, [k]: v })} />)}
      <Btn small title={d ? w('again', 'Make them again') : w('make', 'Write the drafts')} disabled={busy || text.trim().length < 8 || !kinds.length} style={{ marginTop: S.sm }} onPress={make} /></>}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : null}
    {d ? all.filter(([k]) => d[k]).map(([k, l, g]) => <View key={k} style={{ borderTopWidth: 1, borderTopColor: C.line, marginTop: S.md, paddingTop: S.sm }}><Text style={T.h3}>{l}</Text>
      <Field value={d[k]!.text} onChangeText={v => setD({ ...d, [k]: { ...d[k]!, text: v } })} multiline maxLength={k === 'ad' ? 300 : 2200} accessibilityLabel={l} /><Btn small kind="ghost" icon="send" title={g} disabled={!d[k]!.text.trim()} onPress={() => go(k)} /></View>) : null}
    {d ? <Text style={[T.small, { marginTop: S.sm }]}>{w('safe', 'Nothing is sent, posted or paid yet. You do that on the next page.')}</Text> : null}</Card>;
}
