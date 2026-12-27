// R171 (vibeloop7, features.flicksMoreSheet, OFF): the "..." on a full-screen Flick opens one sheet with
// Why am I seeing this, Interested, Not interested, Remix, Use as template, Playback speed and Report.
// Every row uses a route that already exists; Use as template needs features.flicksTemplate (GET /posts/{id}/template).
import { vsp } from '../theme/tokens';
import { slotsOf } from '../lib/socialMore';
import { t as $t, useSwitch } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useState } from 'react';
import { View, Text, Pressable, ScrollView, StyleSheet } from 'react-native';
import { create } from 'zustand';
import { Mo } from '../lib/motionKit';
import { Ev } from '../lib/motionEvent';
import { MoModal } from '../lib/motion';
import { call, online } from '../lib/api';
import { sendReport, type ReportState } from '../lib/report';
import { C, S, T } from '../theme/tokens';
import { Icon } from './Icon';
import { sheetRows } from '../lib/flickSheet';
import { date } from '../lib/locale';
import { useSoundPick } from '../store/useSoundPick';
import { SaveMedia } from './SaveMedia';     // R187 §20: Save in the Flicks sheet (bg vibeloop4)

/** The speed picked in the sheet, for every Flick until changed (FlickParts reads it while the switch is on). */
export const useFlickRate = create<{ rate: number | null; set: (r: number | null) => void }>(set => ({ rate: null, set: r => set({ rate: r }) }));   // null = follow the post's own speed
export const SHEET_RATES = [0.5, 1, 1.5, 2];
export const REPORT_KEYS = ['spam', 'nudity', 'hate', 'violence', 'child_safety', 'misinformation', 'other'];
const reasonWords = (): [string, string][] => [['spam', $t("app.components.FlickMore.r_spam", "Spam")], ['nudity', $t("app.components.FlickMore.r_nudity", "Nudity or sexual content")],
  ['hate', $t("app.components.FlickMore.r_hate", "Hate or harassment")], ['violence', $t("app.components.FlickMore.r_violence", "Violence")], ['child_safety', $t("app.components.FlickMore.r_child_safety", "Child safety")],
  ['misinformation', $t("app.components.FlickMore.r_misinformation", "Misinformation")], ['other', $t("app.components.FlickMore.r_other", "Something else")]];

type P = { post: any; navigation: any; onHidden: (id: string) => void; /** opens the sound panel, on a page where the speaker stands alone */ onSound?: () => void; /** side buttons a short phone has no room for */ moved?: { i: string | null; l: string; a?: string; on: () => void }[] };
function FlickMoreRaw({ post: p, navigation, onHidden, onSound, moved }: P) {
  const on = useSwitch('flicksMoreSheet'); const algoOn = useSwitch('myAlgorithm'); const templateOn = useSwitch('flicksTemplate'); const duetOk = useSwitch('duets'); const dlOn = useSwitch('mediaDownloads'); const flickDlOn = useSwitch('flicksDownloads'); const saveOn = dlOn && flickDlOn;   // R187 §20 (both hooks always run)
  const [open, setOpen] = useState(false); const [view, setView] = useState<'menu' | 'why' | 'speed' | 'report' | 'save' | 'info'>('menu'); const rajiOn = useSwitch('rji');
  const [why, setWhy] = useState<string[] | null>(null); const [msg, setMsg] = useState<string | null>(null); const [rep, setRep] = useState<ReportState>('idle');
  const rate = useFlickRate(x => x.rate);
  if (!on) return null;
  const mine = p.by === 'me'; const video = p.mediaKind === 'video' || p.kind === 'motion';
  const close = () => { setOpen(false); setView('menu'); setMsg(null); };
  const fail = (e: any) => setMsg(e?.message || $t("app.components.FlickMore.try_again", "That did not work. Please try again."));
  const act: Record<string, () => void> = {
    why: () => { setView('why'); setWhy(null); call<any>('GET', `/posts/${p.id}/why`).then(r => setWhy(((r.details?.length ? r.details.map((d: any) => d.text) : (r.reasons ?? []).map((x: any) => (typeof x === 'string' ? x : x.text ?? ''))) as string[]).filter(Boolean))).catch(fail); },
    interested: () => call('POST', '/me/content-prefs', p.interest ? { module: 'glow', kind: 'interested', targetType: 'topic', target: String(p.interest).toLowerCase() } : { module: 'glow', kind: 'interested', targetType: 'author', target: p.by })
      .then(() => setMsg($t("app.components.FlickMore.more_like_this", "You will see more like this."))).catch(fail),
    not: () => call('POST', `/posts/${p.id}/not-interested`, { reason: 'post' }).then(() => { close(); onHidden(p.id); }).catch(fail),
    remix: () => { close(); navigation.navigate('Duet', { id: p.id }); },
    template: () => call<any>('GET', `/posts/${p.id}/template`).then(async r => {
      // Sound picker line: goes once bg vibeloop7's Studio reads `preset` (until then the composer only knows the picked sound).
      if (r?.sound?.id) { const d = await call<any>('GET', `/sounds/${encodeURIComponent(r.sound.id)}`).catch(() => null); const x = d?.sound; if (x?.id) useSoundPick.getState().set({ id: x.id, title: x.title, artist: x.artist, url: x.url, durationSec: x.durationSec }); }
      const slots = slotsOf(r?.cuts); close(); if (slots.length > 1) return navigation.navigate('JoinClips', { slots });
      navigation.navigate('NewPost', { mode: 'post', camera: true, preset: r }); }).catch(fail),
    algo: () => { close(); navigation.navigate('MyAlgorithm'); },
    info: () => setView('info'),
    raji: () => { close(); navigation.navigate('RjiAi', { ask: `${$t('app.components.FlickMore.raji_ask', 'Tell me about this video')}: ${String(p.text ?? '').slice(0, 200)}` }); },
    audio: () => { const x = p.sound; if (x?.id) useSoundPick.getState().set({ id: x.id, title: x.title, artist: x.artist, url: x.url, durationSec: x.durationSec }); close(); navigation.navigate('NewPost', { mode: 'post', camera: true }); },
    speed: () => setView('speed'),
    save: () => setView('save'),
    report: () => setView('report'),
  };
  const LABEL: Record<string, [string, string]> = {
    info: ['bulb', $t('app.components.FlickMore.info', 'About this video')], raji: ['spark', $t('app.components.FlickMore.raji', 'Ask RAJI')], audio: ['music', $t('app.components.FlickMore.audio', 'Use this sound')],
    why: ['bulb', $t("app.components.FlickMore.why", "Why am I seeing this")], interested: ['heart', $t("app.components.FlickMore.interested", "Interested")],
    not: ['close', $t("app.components.FlickMore.not_interested", "Not interested")], remix: ['play', $t("app.components.FlickMore.remix", "Twist")],
    template: ['film', $t("app.components.FlickMore.template", "Use as template")], save: ['download', $t("app.r187.flick_save", "Save")], speed: ['clock', $t("app.components.FlickMore.speed", "Playback speed")],
    algo: ['spark', $t("app.screens.MyAlgorithm.title", "Your algorithm")],
    report: ['flag', $t("app.components.FlickMore.report", "Report")],
  };
  return (
    <>
      <Pressable onPress={() => setOpen(true)} accessibilityRole="button" accessibilityLabel={$t("app.components.FlickMore.more", "More options")} style={{ alignItems: 'center' }}>
        <Mo motionKey="glow.r171_flick_more_open" trigger={open}><View style={s.btn}><Icon name="more" size={24} color="#fff" /></View></Mo></Pressable>
      {open ? <MoModal visible transparent animationType="slide" onRequestClose={close}>
        <Pressable style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.5)' }} onPress={close} accessibilityRole="button" accessibilityLabel={$t("app.components.FlickMore.close", "Close")} />
        <View style={s.sheet}><ScrollView keyboardShouldPersistTaps="handled">
          {view === 'menu' ? sheetRows({ video, duetOk, templateOn, mine, saveOn, algoOn, rajiOn, hasSound: !!p.sound?.id }).map(k => (
            <Pressable key={k} onPress={() => { setMsg(null); if (!online()) return setMsg($t("app.components.FlickMore.offline", "You are offline.")); act[k](); }} style={s.row} accessibilityRole="button">
              {k === 'remix' ? <Ev motionKey="glow.remix_button" kind="fan"><Icon name={LABEL[k][0] as any} size={18} color={C.ink} /></Ev> : <Icon name={LABEL[k][0] as any} size={18} color={C.ink} />}<Text style={s.rowT}>{LABEL[k][1]}{k === 'speed' && rate != null ? ` · ${rate}×` : ''}</Text></Pressable>)) : null}
          {view === 'menu' ? moved?.map(b => <Pressable key={b.l} onPress={() => { close(); b.on(); }} style={s.row} accessibilityRole="button"><Icon name={b.i as any} size={18} color={C.ink} /><Text style={s.rowT}>{b.a ?? b.l}</Text></Pressable>) : null}
          {view === 'menu' && video && onSound ? <Pressable onPress={() => { close(); onSound(); }} style={s.row} accessibilityRole="button"><Icon name="music" size={18} color={C.ink} /><Text style={s.rowT}>{$t('app.components.FlickMore.sound_settings', 'Sound settings')}</Text></Pressable> : null}
          {view === 'why' ? <View><Text style={T.h3}>{LABEL.why[1]}</Text>{why === null ? <Text style={T.small}>{$t("app.components.FlickMore.loading", "Loading...")}</Text>
            : why.length ? why.map((w, i) => <Text key={i} style={[T.small, { marginTop: 6 }]}>{w}</Text>) : <Text style={T.small}>{$t("app.components.FlickMore.fresh", "It is a fresh Flick from your network.")}</Text>}</View> : null}
          {view === 'info' ? <View style={{ gap: S.xs }}><Text style={T.h3}>{LABEL.info[1]}</Text>
            <Text style={T.body}>{p.authorName ?? p.by}{p.handle ? ` · @${p.handle.replace(/^@/, '')}` : ''}</Text>
            {p.createdAt ? <Text style={T.small}>{date(new Date(p.createdAt).getTime())}</Text> : null}
            {p.sound?.title ? <Text style={T.small}>{$t('app.components.FlickMore.sound', 'Sound')}: {p.sound.title}{p.sound.artist ? ` · ${p.sound.artist}` : ''}</Text> : null}
            {p.text ? <Text style={T.small} numberOfLines={6}>{p.text}</Text> : null}</View> : null}
          {view === 'speed' ? <View><Text style={T.h3}>{LABEL.speed[1]}</Text><View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}>
            {SHEET_RATES.map(r => <Pressable hitSlop={{ top: 5, bottom: 5, left: 4, right: 4 }} key={r} onPress={() => { useFlickRate.getState().set(r); close(); }} accessibilityRole="button" accessibilityState={{ selected: r === rate }} style={[s.chip, r === rate && { backgroundColor: C.violet }]}>
              <Text style={{ color: r === rate ? '#fff' : C.ink, fontWeight: '700' }}>{r}×</Text></Pressable>)}</View></View> : null}
          {view === 'save' ? <SaveMedia postId={p.id} done={close} /> : null}
          {view === 'report' ? <View><Text style={T.h3}>{LABEL.report[1]}</Text>
            {rep === 'sent' ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.components.FlickMore.reported", "Reported. Our team will review it.")}</Text>
              : reasonWords().map(([k, l]) => <Pressable key={k} disabled={rep !== 'idle'} onPress={() => sendReport(call as any, p.id, `flick:${k}`, setRep, setMsg)} style={s.row} accessibilityRole="button"><Text style={s.rowT}>{l}</Text></Pressable>)}</View> : null}
          {msg ? <Text accessibilityRole="alert" style={[T.small, { marginTop: S.sm }]}>{msg}</Text> : null}
        </ScrollView></View>
      </MoModal> : null}
    </>
  );
}

const s = liveSheet(() => StyleSheet.create({
  btn: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.25)' },
  sheet: { maxHeight: '70%', backgroundColor: C.bg, borderTopLeftRadius: 20, borderTopRightRadius: 20, padding: S.md },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(12), borderBottomWidth: StyleSheet.hairlineWidth, borderColor: C.line },
  rowT: { color: C.ink, fontWeight: '600', flex: 1 },
  chip: { paddingHorizontal: vsp(14), paddingVertical: vsp(8), borderRadius: 16, borderWidth: 1, borderColor: C.line },
}));

/** vl2 20 Dec: the menu's rows blinked while it opened (the video page draws again often); same post, same menu. */
export const FlickMore = React.memo(FlickMoreRaw, (a, b) => a.post === b.post && !a.onSound === !b.onSound);
