// My card (features.loopPrint, OFF): the picture on top of the share card (components/ShareProfileCard) with the person's own loop print, in colours they choose, saved as a picture.
// Only the name, the @name and the address of the profile are on it, the same three that the card always showed; their own avatar only when they put it there.
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, Text, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, G, Image as Pic, Path, Rect, Text as Words } from 'react-native-svg';
import { mediaUri } from '../components/AudioPlayer';
import { Btn, Chip } from '../components/UI';
import { useDo } from '../ideas/kit';
import { t as $t } from '../lib/config';
import { dataOf } from '../lib/dataOf';
import { picsOf } from '../lib/people';
import { savePng } from '../lib/savePng';
import { usePeople } from '../lib/usePeople';
import { C, S, T } from '../theme/tokens';
import { PrintTiles, usePrintIds } from './LoopPrint';
import { openSets, ownSet } from './printRules';

const K = 'app.engines.MyCard.', W = 240, H = 320;
const setName = (id: string) => ({ loopvib: 'LoopVib', coral: $t(K + 'coral', 'Coral night'), lime: $t(K + 'lime', 'Lime'), lilac: $t(K + 'lilac', 'Lilac'), bubble: $t(K + 'bubble', 'Bubble'), lagoon: $t(K + 'lagoon', 'Lagoon'), marigold: $t(K + 'marigold', 'Marigold'), sky: $t(K + 'sky', 'Sky'), paper: $t(K + 'paper', 'Paper'), ultra: $t(K + 'ultra', 'Ultra'), cherry: $t(K + 'cherry', 'Cherry'), ice: $t(K + 'ice', 'Ice') } as Record<string, string>)[id] ?? id;
const cut = (s: string, n: number) => { const l = [...s]; return l.length > n ? l.slice(0, n - 1).join('') + '…' : s; };

export function MyCardArt({ name, handle, link }: { name: string; handle: string; link: string }) {
  const ids = usePrintIds(), [pick, setPick] = useState<string | null>(null), set = pick && ids.includes(pick) ? pick : ownSet(handle, ids), svg = useRef<any>(null), { run, busy, toast, show } = useDo();
  const size = Math.min(280, useWindowDimensions().width - 96), at = '@' + handle.replace(/^@/, '');
  // the own avatar on the card (features.avatarUse, OFF): only when its pictures are made and checked, and only when the person puts it there
  const { people } = usePeople('pictures'), face = people?.mine?.allowed && !people.mine.stale && !people.mine.sets['']?.waiting ? picsOf(people, 'mine') : null, url = face?.pics.plain, [me, setMe] = useState<string | null>(null), [want, setWant] = useState(false);
  useEffect(() => { if (!want || !url) return setMe(null); let live = true; dataOf(mediaUri(url)).then(d => { if (live) setMe(d); }, () => { if (live) { setWant(false); show($t(K + 'no_avatar', 'Your avatar could not be loaded.'), 'err'); } }); return () => { live = false; }; }, [want, url]);   // eslint-disable-line react-hooks/exhaustive-deps
  const png = () => new Promise<string>((ok, no) => { const wrong = () => no(new Error($t(K + 'no_pic', 'The picture could not be made here.'))); if (!svg.current?.toDataURL) return wrong(); const t = setTimeout(wrong, 10_000); svg.current.toDataURL((x: string) => { clearTimeout(t); x ? ok(x.replace(/^data:image\/png;base64,/, '').replace(/\s/g, '')) : wrong(); }, { width: 1080, height: 1440 }); });
  return <View style={{ alignItems: 'center', gap: S.sm, alignSelf: 'stretch' }}>
    <View accessible accessibilityRole="image" accessibilityLabel={`${$t(K + 'title', 'My card')}. ${name}, ${at}`} style={{ width: size, height: size * H / W, borderRadius: 24, overflow: 'hidden' }}>
      <Svg ref={svg} width={size} height={size * H / W} viewBox={`0 0 ${W} ${H}`}>
        <PrintTiles who={handle} set={set} cols={6} rows={8} />
        {me ? <><Pic href={me} x={20} y={24} width={200} height={220} preserveAspectRatio="xMidYMax meet" /><Rect x={176} y={12} width={52} height={18} rx={9} fill="#10121C" opacity={0.7} /><Words x={202} y={25} fill="#FFFFFF" fontSize={11} fontWeight="700" textAnchor="middle">{$t('app.screens.MyAvatar.mark', 'Avatar')}</Words></> : null}
        <Rect x={0} y={244} width={W} height={76} fill="#0B1022" />
        <G><Rect x={14} y={262} width={40} height={40} rx={11} fill="#2F6BFF" /><Path d="M31.3 272.3A11 11 0 1 0 44.7 279" fill="none" stroke="#FFFFFF" strokeWidth={4} strokeLinecap="round" /><Circle cx={34} cy={282} r={4.4} fill="#FFB21E" /></G>
        <Words x={64} y={277} fill="#FFFFFF" fontSize={16} fontWeight="700">{cut(name, 18)}</Words>
        <Words x={64} y={292} fill="#C9D2F0" fontSize={11}>{cut(at, 28)}</Words>
        <Words x={64} y={306} fill="#C9D2F0" fontSize={9}>{cut(link.replace(/^https?:\/\//, ''), 34)}</Words>
      </Svg></View>
    <Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'yours', 'Your @name makes this pattern.')}</Text>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ alignSelf: 'stretch', flexGrow: 0 }}>
      {openSets(ids).map(s => <Pressable key={s.id} onPress={() => setPick(s.id)} accessibilityRole="radio" accessibilityState={{ checked: s.id === set }} aria-checked={s.id === set} accessibilityLabel={setName(s.id)} style={{ width: 52, height: 52, borderRadius: 15, padding: 3, borderWidth: 2, borderColor: s.id === set ? C.violet : 'transparent' }}>
        <View style={{ flex: 1, borderRadius: 10, overflow: 'hidden' }}><Svg width="100%" height="100%" viewBox="0 0 120 120"><PrintTiles who={handle} set={s.id} cols={3} rows={3} /></Svg></View></Pressable>)}</ScrollView>
    {url ? <Chip label={$t(K + 'avatar', 'My avatar on it')} active={want} onPress={() => setWant(v => !v)} /> : null}
    <Btn small icon="download" title={$t(K + 'save', 'Save card')} disabled={busy || (want && !me)} onPress={() => run(async () => { if (await savePng(await png(), 'my-loopvib-card')) show($t(K + 'saved', 'Picture saved')); })} />{toast}</View>;
}
