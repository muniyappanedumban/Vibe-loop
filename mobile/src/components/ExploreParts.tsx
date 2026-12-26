// R72 slice 3 (vibeloop7): Explore (Drift) parts, each behind its own admin switch (features.<name> === true, OFF by default).
// exploreCaptions: a caption under each tile, long ones fade out with "more". exploreCollabAvatars: both faces on a collab Drop.
// explorePeek: long-press a tile for a bigger look without leaving the grid; inside it, each with its own switch: the image
// description (exploreAltText), reactions (exploreReactions), save to a Save Stack (exploreSaveToCollection), translation
// (exploreTranslate, also needs features.translation) and, on your own Drop, its reach after publish (exploreOwnStats).
// exploreSuggestions: people to follow, from GET /onboarding/suggestions; "Not now" hides one on this phone, Shuffle reorders.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { t as $t, useSwitch } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, ScrollView, StyleSheet } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import Svg, { Polyline } from 'react-native-svg';
import { LinearGradient } from 'expo-linear-gradient';
import { MoModal } from '../lib/motion';
import { Mo } from '../lib/motionKit';
import { call, online, useSession } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { Avatar, Btn } from './UI';
import { Media } from './Lens';
import { VibeMoji } from './VibeMoji';
import { Translate } from './ReadTranslate';
import { mediaUri } from '../lib/mediaUri';
import { pictureOf } from '../lib/uploads';
import { useSocial, creator, followLabel, type Post } from '../store/useSocial';
import { canLike } from '../lib/postInteractions';
import { lensOf } from '../lib/config';

const LONG = 80;

/** Under a tile: collab faces and the caption. Nothing at all while both switches are off. */
export function TileExtras({ p }: { p: Post }) {
  const capOn = useSwitch('exploreCaptions'); const collabOn = useSwitch('exploreCollabAvatars'); const [open, setOpen] = useState(false);
  const c = creator(p.by, p.authors); const collab = collabOn && !!p.collab && (p as any).collabStatus !== 'pending' && (p as any).collabStatus !== 'declined';
  const text = (p.text ?? '').trim();
  if (!collab && !(capOn && text)) return null;
  const long = text.length > LONG;
  return (
    <View style={{ paddingHorizontal: vsp(2), paddingTop: vsp(4) }}>
      {collab ? <Mo motionKey="glow.r72_glow_feed_collab_avatars_merge" style={{ flexDirection: 'row', alignItems: 'center', marginBottom: 2 }}>
        <View accessible accessibilityLabel={$t("app.components.ExploreParts.collab_by", "By {a} and {b}").replace('{a}', c.handle).replace('{b}', String(p.collab))} style={{ flexDirection: 'row', alignItems: 'center' }}>
          <Avatar name={c.name} hue={c.hue} size={18} /><View style={{ marginLeft: -6 }}><Avatar name={String(p.collab)} hue={(c.hue + 120) % 360} size={18} /></View>
          <Text style={[T.tiny, { marginLeft: 4 }]} numberOfLines={1}>{c.handle} × {p.collab}</Text></View>
      </Mo> : null}
      {capOn && text ? <View>
        <Text style={[T.small, { color: C.ink }]} numberOfLines={open ? undefined : 2}>{text}</Text>
        {long && !open ? <Mo motionKey="glow.r72_glow_feed_long_caption_fade_mask" style={s.fadeWrap}>
          <LinearGradient pointerEvents="none" colors={['rgba(255,255,255,0)', C.bg]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={s.fade} />
          <Pressable onPress={() => setOpen(true)} accessibilityRole="button" hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} style={{ backgroundColor: C.bg, paddingLeft: vsp(2) }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t("app.components.ExploreParts.more", "more")}</Text></Pressable>
        </Mo> : null}
      </View> : null}
    </View>
  );
}

/** The long-press look at one Drop. */
export function ExplorePeek({ p, onClose, navigation }: { p: Post | null; onClose: () => void; navigation: any }) {
  const altOn = useSwitch('exploreAltText'), reactOn = useSwitch('exploreReactions'), saveOn = useSwitch('exploreSaveToCollection'), trOn = useSwitch('exploreTranslate'), statsOn = useSwitch('exploreOwnStats');
  const so = useSocial(); const [burst, setBurst] = useState(0); const [flips, setFlips] = useState(0);
  const [cols, setCols] = useState<{ id: string; name: string; items?: string[] }[] | null>(null); const [savedTo, setSavedTo] = useState<string | null>(null); const [saveErr, setSaveErr] = useState<string | null>(null); const [saveN, setSaveN] = useState(0);
  const [reach, setReach] = useState<number[] | null>(null);
  const id = p?.id;
  useEffect(() => { setSavedTo(null); setSaveErr(null); setReach(null); setCols(null);
    if (!id || !online()) return;
    if (saveOn) call<any[]>('GET', '/collections').then(r => setCols(r)).catch(() => setCols([]));
    if (statsOn && p?.mine) call<any>('GET', `/posts/${id}/insights`).then(r => setReach((r.windows ?? []).filter((w: any) => w.reached && typeof w.total?.reach === 'number').map((w: any) => w.total.reach))).catch(() => setReach([]));
  }, [id, saveOn, statsOn]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!p) return null;
  const c = creator(p.by, p.authors); const alt = (p.media ?? []).map(m => (m as any).alt).find((a: any) => typeof a === 'string' && a.trim()) as string | undefined;
  const mine = so.myReacts[p.id];
  const save = (cid: string, name: string) => call('POST', `/collections/${cid}/items`, { postId: p.id }).then(() => { setSavedTo(name); setSaveErr(null); setSaveN(n => n + 1); }).catch((e: any) => setSaveErr(e?.message ?? 'Not saved'));
  const max = Math.max(1, ...(reach ?? [1]));
  return (
    <MoModal visible transparent animationType="fade" onRequestClose={onClose}>
      <Pressable style={s.backdrop} onPress={onClose} accessibilityRole="button" accessibilityLabel={$t("app.components.ExploreParts.close", "Close")} />
      <View style={s.sheet}>
        <ScrollView contentContainerStyle={{ padding: S.md, gap: S.sm }}>
          <Media uri={pictureOf(p)} hue={p.hue} lens={lensOf(p)} h={320} radius={14} />
          <Text style={[T.small, { fontWeight: '700', color: C.ink }]}>{c.handle}{p.collab ? ` × ${p.collab}` : ''}</Text>
          {p.text ? <Text style={[T.body]}>{p.text}</Text> : null}
          {trOn && p.text ? <Mo motionKey="glow.r72_glow_feed_caption_translate_flip" trigger={flips}><View onTouchEnd={() => setFlips(n => n + 1)}><Translate text={p.text} /></View></Mo> : null}
          {altOn && alt ? <Mo motionKey="glow.r72_glow_feed_alt_text_reveal" now style={s.alt}><Text style={T.tiny}>{$t("app.components.ExploreParts.image_description", "IMAGE DESCRIPTION")}</Text><Text style={T.small}>{alt}</Text></Mo> : null}
          {reactOn && canLike(p) ? <Mo motionKey="glow.r72_glow_feed_reaction_burst_picker" now trigger={burst} style={s.row}>
            {so.reactionPack.slice(0, 6).map(m => <Pressable key={m} onPress={() => { so.react(p.id, `m${m}`); setBurst(n => n + 1); }} accessibilityRole="button" accessibilityState={{ selected: mine === `m${m}` }} accessibilityLabel={$t("app.components.ExploreParts.react", "React")} style={[s.moji, mine === `m${m}` && { backgroundColor: C.violetSoft }]}><VibeMoji id={m} size={30} /></Pressable>)}
          </Mo> : null}
          {saveOn && cols ? <View>
            <Text style={T.tiny}>{$t("app.components.ExploreParts.save_to_stack", "SAVE TO A STACK")}</Text>
            {cols.length ? <View style={[s.row, { flexWrap: 'wrap', marginTop: 4 }]}>{cols.map(x => <Btn key={x.id} small kind="ghost" title={x.name} onPress={() => save(x.id, x.name)} />)}</View>
              : <Text style={T.small}>{$t("app.components.ExploreParts.no_stacks", "No stacks yet. Make one in Save Stack.")}</Text>}
            {savedTo ? <Mo motionKey="glow.r72_glow_feed_saved_to_collection_fly" now trigger={saveN}><Text style={[T.small, { color: linkInk(), fontWeight: '700', marginTop: 4 }]}>{$t("app.components.ExploreParts.saved_to", "Saved to {name}").replace('{name}', savedTo)}</Text></Mo> : null}
            {saveErr ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{saveErr}</Text> : null}
          </View> : null}
          {statsOn && p.mine && reach && reach.length ? <Mo motionKey="glow.r72_glow_feed_post_insights_spark" now style={s.alt}>
            <Text style={T.tiny}>{$t("app.components.ExploreParts.reach_after_publish", "PEOPLE REACHED AFTER PUBLISH")}</Text>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
              <Svg width={120} height={32}><Polyline points={reach.map((v, i) => `${reach.length < 2 ? 60 : (i * 116) / (reach.length - 1) + 2},${30 - (v / max) * 28}`).join(' ')} fill="none" stroke={C.violet} strokeWidth={2} /></Svg>
              <Text style={[T.h3]}>{reach[reach.length - 1]}</Text></View>
          </Mo> : null}
          <View style={s.row}><Btn small title={$t("app.components.ExploreParts.open", "Open")} onPress={() => { onClose(); navigation.navigate('Comments', { id: p.id }); }} /><Btn small kind="ghost" title={$t("app.components.ExploreParts.close", "Close")} onPress={onClose} /></View>
        </ScrollView>
      </View>
    </MoModal>
  );
}

type Sug = { user: { id: string; handle: string; name: string; hue?: number; avatar?: string | null }; reason: string; private: boolean };
import { ownKey } from '../lib/ownPhoneKeys';
const HIDE = () => ownKey('vl.explore.hiddenSuggestions');
/** People to follow, as cards. */
export function ExploreSuggestions({ navigation }: { navigation: any }) {
  const on = useSwitch('exploreSuggestions'); const so = useSocial(); const acct = useSession(x => x.activeId);
  const [list, setList] = useState<Sug[]>([]); const [hidden, setHidden] = useState<string[]>([]); const [shuffles, setShuffles] = useState(0);
  useEffect(() => { setHidden([]); if (!on || !online()) return;
    AsyncStorage.getItem(HIDE()).then(v => v && setHidden(JSON.parse(v))).catch(() => {});
    call<Sug[]>('GET', '/onboarding/suggestions?limit=12').then(setList).catch(() => setList([])); }, [on, acct]);
  if (!on) return null;
  const shown = list.filter(x => !hidden.includes(x.user.id) && !so.blocked.includes(x.user.id));
  if (!shown.length) return null;
  const hide = (uid: string) => { const n = [...hidden, uid].slice(-200); setHidden(n); AsyncStorage.setItem(HIDE(), JSON.stringify(n)).catch(() => {}); };
  const shuffle = () => { setList(l => [...l].sort(() => Math.random() - 0.5)); setShuffles(n => n + 1); };
  return (
    <View style={{ marginBottom: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: 6 }}>
        <Text style={[T.tiny, { flex: 1 }]}>{$t("app.components.ExploreParts.people_to_follow", "PEOPLE YOU MIGHT LIKE")}</Text>
        <Pressable onPress={shuffle} accessibilityRole="button" hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t("app.components.ExploreParts.shuffle", "Shuffle")}</Text></Pressable>
      </View>
      <Mo motionKey="glow.r72_glow_feed_follow_suggestions_shuffle" trigger={shuffles}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
          {shown.map(x => <View key={x.user.id} style={s.card}>{/* R72: useLeave('glow.r72_glow_feed_swipe_to_dismiss_suggestion') (vl4-r72) when joined */}
            <Pressable onPress={() => navigation.navigate('CreatorProfile', { id: x.user.id })} accessibilityRole="button" style={{ alignItems: 'center' }}>
              <Avatar name={x.user.name} hue={x.user.hue ?? 260} size={48} uri={x.user.avatar ? mediaUri(x.user.avatar) : null} />
              <Text style={[T.small, { fontWeight: '700', color: C.ink, marginTop: 4 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.user.name}</Text>
              <Text style={T.tiny} numberOfLines={1}>{x.reason}</Text>
            </Pressable>
            <Btn small title={followLabel(so, x.user.id)} onPress={() => so.follow(x.user.id)} />
            <Pressable onPress={() => hide(x.user.id)} accessibilityRole="button" hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }}><Text style={T.tiny}>{$t("app.components.ExploreParts.not_now", "Not now")}</Text></Pressable>
          </View>)}
        </ScrollView>
      </Mo>
    </View>
  );
}

const s = liveSheet(() => StyleSheet.create({
  fadeWrap: { position: 'absolute', right: 0, bottom: 0, flexDirection: 'row', alignItems: 'flex-end' },
  fade: { width: 36, height: 18 },
  backdrop: { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(0,0,0,0.55)' },
  sheet: { position: 'absolute', left: 16, right: 16, top: 70, bottom: 70, backgroundColor: C.bg, borderRadius: 20, overflow: 'hidden' },
  alt: { backgroundColor: C.surface, borderRadius: 12, padding: vsp(10), gap: 2 },
  row: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  moji: { padding: vsp(4), borderRadius: 12 },
  card: { width: 140, padding: vsp(10), borderRadius: 16, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, alignItems: 'center', gap: 6 },
}));
