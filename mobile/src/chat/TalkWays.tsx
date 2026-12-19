// LoopVib names and places (features.ownNames, OFF): in one talk, the quick ways to send under the box, and the "Together" line on top of it.
// Both only open what the + sheet and the media page already had.
import { vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { useOwnWord } from '../lib/own';
import { sharedOf } from '../lib/ownLook';
import { CC } from './theme';
import { CChip, ct } from './ui';
import { parseToken } from './smart';
import { isMediaAtt } from './media';
import type { Msg } from './useChat';

const K = 'app.components.OwnLook.';
export function TalkWays({ photo, voice, place, money }: { photo?: () => void; voice?: () => void; place?: () => void; money?: () => void }) {
  const ways = ([['photo', 'Photo', photo], ['voice', 'Voice', voice], ['place', 'Place', place], ['money', 'Money', money]] as const).filter(w => w[2]); if (!ways.length) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8, paddingHorizontal: vsp(4) }}>{ways.map(([k, l, go]) => <CChip key={k} label={$t(K + 'way_' + k, l)} onPress={go!} />)}</View>;
}

/** What you two shared lately: counted from the messages on this phone, so it says "lately" and never a total. */
export function TalkTogether({ msgs, onOpen }: { msgs: Msg[]; onOpen: () => void }) {
  const word = useOwnWord(); const n = sharedOf(msgs.map(m => ({ kind: isMediaAtt((m as any).attachment) ? 'image' : null, plan: parseToken(m.plain ?? m.text ?? '')?.t === 'timer', link: /https?:\/\/\S+/.test(m.plain ?? m.text ?? '') })));
  const parts = [n.photos ? (n.photos === 1 ? $t(K + 'one_photo', '1 photo') : $t(K + 'n_photos', '{n} photos').replace('{n}', String(n.photos))) : '', n.plans ? (n.plans === 1 ? $t(K + 'one_plan', '1 plan') : $t(K + 'n_plans', '{n} plans').replace('{n}', String(n.plans))) : '', n.links ? (n.links === 1 ? $t(K + 'one_link', '1 link') : $t(K + 'n_links', '{n} links').replace('{n}', String(n.links))) : ''].filter(Boolean);
  if (!parts.length) return null;
  return <Pressable onPress={onOpen} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 44, paddingHorizontal: vsp(12), paddingVertical: vsp(6), marginBottom: 6, borderRadius: 16, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line }}>
    <View style={{ flex: 1 }}><Text style={{ fontWeight: '800', color: CC.ink }}>{word('together', 'Tagged')}</Text><Text style={ct.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{$t(K + 'lately', 'Lately:')} {parts.join(', ')}</Text></View>
    <Text style={{ fontWeight: '800', color: CC.teal }}>{$t(K + 'open', 'Open')}</Text></Pressable>;
}
