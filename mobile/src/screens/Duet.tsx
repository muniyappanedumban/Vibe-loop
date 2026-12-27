// Duets (EM-13-052, API on the server's the duet branch): record or pick your own video to play side by side with a
// public video Drop. The server checks permission (author + account switch, no teens, no duet of a duet) and joins the
// two clips in the render worker; until that's done the feed plays both clips side by side.
import { useConfig } from '../lib/config';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Toggle, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useStore } from '../store/useStore';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { Ev } from '../lib/motionEvent';
import { mediaUri } from '../lib/mediaUri';
import { VideoClip } from '../components/VideoClip';
import { useSwitch } from '../lib/config';
import { useEngineValues } from '../lib/socialEngines';

const why = (e: any) => e?.status === 503 ? 'Side by Side are switched off right now.' : e?.status === 403 ? 'The creator doesn\'t allow pairclips on this video.' : e?.status === 404 ? 'This video isn\'t available.' : e?.message ?? 'Something went wrong';

/** Side-by-side player for a duet Drop that hasn't been rendered yet. Returns null for anything else. */
export function DuetPlayer({ post, h = 360 }: { post: any; h?: number }) {
  const e = post?.edit; if (!e?.duetOf || e.rendered || !e.duetMediaUrl || !post.mediaUrl || e.duetLayout === 'stitch') return null;   // a stitch plays as one video once it is made
  const top = e.duetLayout === 'top';      // 'stage' is one picture once it is made; until then the two stand side by side
  return (
    <View style={{ flexDirection: top ? 'column' : 'row', height: h, gap: 2, backgroundColor: '#000', borderRadius: 14, overflow: 'hidden' }}>
      <View style={{ flex: 1 }}><VideoClip uri={mediaUri(e.duetMediaUrl)!} h={top ? h / 2 : h} /></View>
      <View style={{ flex: 1 }}><VideoClip uri={mediaUri(post.mediaUrl)!} h={top ? h / 2 : h} sound low /></View>
    </View>
  );
}

/** duetPlus (OFF): how well the two move together, from the pictures of both videos. The server counts it when it joins them. */
export function DuetScore({ edit }: { edit: any }) {
  const on = useSwitch('duetPlus'); const { duetScore } = useEngineValues('duetPlus'); const x = edit?.duetSync; if (!on || !duetScore || !edit?.duetOf || typeof x?.score !== 'number') return null;
  const p = Math.max(0, Math.min(100, Math.round(x.score))); const late = (Number(x.late) || 0) / 1000; const say = p > 85 ? $t('app.screens.Duet.score_top', 'Perfect') : p > 65 ? $t('app.screens.Duet.score_mid', 'So close') : $t('app.screens.Duet.score_low', 'Almost');
  const line = $t('app.screens.Duet.score', '{n}% in sync').replace('{n}', String(p)); const lag = Math.abs(late) >= 0.1 ? (late > 0 ? $t('app.screens.Duet.late', '{n} s late') : $t('app.screens.Duet.early', '{n} s early')).replace('{n}', Math.abs(late).toFixed(1)) : '';
  return <View accessible accessibilityLabel={[line, say, lag].filter(Boolean).join(', ')} style={{ marginHorizontal: 12, marginTop: 8, height: 30, borderRadius: 15, backgroundColor: 'rgba(20,8,30,.78)', overflow: 'hidden', justifyContent: 'center' }}>
    <View style={{ position: 'absolute', left: 4, top: 4, bottom: 4, borderRadius: 11, width: `${Math.max(45, p - 3)}%`, backgroundColor: p > 85 ? '#3dffa8' : p > 65 ? '#ffe04a' : '#ff9aa8' }} />
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: 14 }}><Text style={{ color: '#1a0820', fontWeight: '800' }}>{line}</Text><Text style={{ color: p > 82 ? '#1a0820' : '#fff', fontWeight: '700' }}>{lag || say}</Text></View></View>;
}

export function Duet({ navigation, route }: any) {
  const pid: string = route?.params?.id; const { toast, show } = useToast();
  const [layout, setLayout] = useState<'side' | 'top' | 'stitch' | 'stage'>('side'); const plus = useSwitch('duetPlus'); const [fix, setFix] = useState(true); const stitchOn = useConfig(s => (s.cfg.features as any).stitch === true); const [secs, setSecs] = useState(3); /* R164 stitch (OFF) */ const [text, setText] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const [duets, setDuets] = useState<any[] | null>(null);
  useEffect(() => { call<{ items: any[] }>('GET', `/posts/${pid}/duets`).then(r => setDuets(r.items)).catch(() => setDuets(null)); }, [pid]);
  const make = async (src: 'camera' | 'gallery') => {
    try {
      const m = await pickMedia(src, 'videos'); if (!m) return;
      setBusy('Uploading…'); const up = await uploadMedia(m.uri, m.mime, m.name, p => setBusy(`Uploading ${Math.round(p * 100)}%`));
      setBusy('Posting…'); const d = await call<any>('POST', `/posts/${pid}/duet`, { mediaUrl: up.url, text: text.trim(), layout, ...(layout === 'stitch' ? { stitchSec: secs } : plus ? { fixTime: fix } : {}) });
      show('Side by Side posted'); navigation.replace?.('PostDetail', { id: d.id }) ?? navigation.goBack();
    } catch (e: any) { show(why(e), 'err'); } finally { setBusy(null); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Duet.duet", "Pairclip")} sub={$t("app.screens.Duet.your_video_next_to_theirs", "Your video next to theirs")} />
      <Card style={{ marginBottom: 10 }}>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.Duet.layout", "Layout")}</Text>
        <Ev motionKey="glow.duet_split" kind="slide" trigger={layout}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
          <Chip label={$t("app.screens.Duet.side_by_side", "Side by side")} active={layout === 'side'} onPress={() => setLayout('side')} /><Chip label={$t("app.screens.Duet.top_and_bottom", "Top and bottom")} active={layout === 'top'} onPress={() => setLayout('top')} />
        {plus ? <Chip label={$t("app.screens.Duet.stage", "Same stage")} active={layout === 'stage'} onPress={() => setLayout('stage')} /> : null}
        {stitchOn ? <Chip label={$t("app.screens.Duet.stitch", "Theirs first, then mine")} active={layout === 'stitch'} onPress={() => setLayout('stitch')} /> : null}
        </View></Ev>
        {layout === 'stitch' && stitchOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginBottom: 10 }}><Text style={T.small}>{$t("app.screens.Duet.stitch_secs", "Seconds of theirs:")}</Text>{[1, 2, 3, 4, 5].map(n => <Chip key={n} label={String(n)} active={secs === n} onPress={() => setSecs(n)} />)}</View> : null}
        {plus && layout !== 'stitch' ? <Row icon="spark" title={$t("app.screens.Duet.fix_time", "Match the beat")} sub={$t("app.screens.Duet.fix_time_sub", "If you started late, your video starts a little earlier.")} right={<Toggle value={fix} onChange={setFix} label={$t("app.screens.Duet.fix_time", "Match the beat")} />} /> : null}
        <Field value={text} onChangeText={setText} placeholder={$t("app.screens.Duet.say_something_optional", "Say something (optional)")} maxLength={300} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
          <Btn title={$t("app.screens.Duet.record", "Record")} icon="camera" disabled={!!busy} onPress={() => make('camera')} /><Btn kind="ghost" title={$t("app.screens.Duet.pick_a_video", "Pick a video")} disabled={!!busy} onPress={() => make('gallery')} />
        </View>
        {busy ? <Text style={[T.small, { marginTop: 8 }]}>{busy}</Text> : null}
        <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.Duet.only_your_own_video_is_uploaded_the_orig", "Only your own video is uploaded. The original creator is credited and can switch this off for their videos.")}</Text>
      </Card>
      {duets?.length ? <Card><Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.Duet.duets_of_this_video", "Pairclips of this video")}</Text>
        {duets.map(d => <Row key={d.id} icon="play" title={d.text || $t("app.screens.Duet.duet", "Pairclip")} sub={d.author?.name ?? d.by ?? ''} onPress={() => navigation.navigate('PostDetail', { id: d.id })} />)}</Card> : null}
    </Screen>{toast}</View>
  );
}

/** Settings → who can duet my videos (account-wide; teens are always off on the server). */
export function DuetSettings() {
  const saved = useStore(s => (s.settings as any).allowDuets !== false); const [allow, setAllow] = useState(saved); const { toast, show } = useToast();
  const set = (v: boolean) => { setAllow(v); call('PUT', '/me/duet-settings', { allow: v }).then(() => { useStore.setState(s => ({ settings: { ...s.settings, allowDuets: v } as any })); show(v ? 'Side by Side allowed' : 'Side by Side turned off'); }).catch(e => { setAllow(!v); show(why(e), 'err'); }); };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Duet.duets", "Pairclips")} sub={$t("app.screens.Duet.let_others_put_their_video_next_to_yours", "Let others put their video next to yours")} />
      <Card><Row icon="play" title={$t("app.screens.Duet.allow_duets_on_my_videos", "Allow pairclips on my videos")} sub={$t("app.screens.Duet.you_can_also_turn_it_off_for_a_single_vi", "You can also turn it off for a single video from its ⋯ menu")} right={<Toggle value={allow} onChange={set} label={$t("app.screens.Duet.allow_duets", "Allow pairclips")} />} /></Card>
    </Screen>{toast}</View>
  );
}
