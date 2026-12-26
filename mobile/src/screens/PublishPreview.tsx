// R187 section 18: the per-destination preview in the publish flow. Shows the post as it will appear in each destination
// and says, in words, why a destination refuses it. The rules are publishRules.ts (the same table the server checks when
// features.publishRules is ON). Drift is a Drop (owner, 8 Dec): it shows Drops, so it follows the Feed rule.
// Reached from the composer with { mode, text, photos, videos }. Read-only: it publishes nothing.
import React, { useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Chip } from '../components/UI';
import { publishProblem, type Destination } from '../lib/publishRules';
import { t as $t, useSwitch } from '../lib/config';
import { EditedMedia } from '../components/EditedMedia';
import { CanvasText } from '../components/CanvasText';
import { CanvasDrawing } from '../components/CanvasDrawing';
import { mediaUri } from '../lib/mediaUri';
import { count } from '../lib/plural';

type Dest = 'feed' | 'profile' | 'story' | 'flicks' | 'drift';
const DESTS: { key: Dest; label: string; kind: Destination }[] = [
  { key: 'feed', label: 'Feed', kind: 'post' },
  { key: 'profile', label: 'Profile grid', kind: 'post' },
  { key: 'story', label: 'Story', kind: 'story' },
  { key: 'flicks', label: 'Videos', kind: 'flick' },
  { key: 'drift', label: 'Drift', kind: 'post' },
];

/** Why this destination refuses the media, or null. Flicks take one video and nothing else; the rest follow publishRules. */
export function refusal(kind: Destination, photos: number, videos: number): string | null {
  return publishProblem(kind, { photos, videos });   // one table for every destination, Flicks included (the server applies the same)
}

export function PublishPreview({ navigation, route }: any) {
  const p = route?.params ?? {};
  const photos = Number(p.photos) || 0, videos = Number(p.videos) || 0;
  const [dest, setDest] = useState<Dest>('feed');
  const rulesOn = useSwitch('publishRules');
  const d = DESTS.find(x => x.key === dest) ?? DESTS[0];
  // With publishRules OFF the server does not check, so the screen says so instead of hiding a refusal that may come later.
  const why = rulesOn ? refusal(d.kind, photos, videos) : null;
  return (
    <Screen>
      <Header title={$t('app.screens.PublishPreview.title', 'Preview')} sub={$t('app.screens.PublishPreview.sub', 'What each place allows')} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
        {DESTS.map(x => <Chip key={x.key} label={x.label} active={x.key === dest} onPress={() => setDest(x.key)} />)}
      </View>
      <Card>
        {/* The same composition as the posted Glow card (screens/Social.tsx): the media with its edit, then the text layers and drawing. */}
        {p.uri ? (
          <EditedMedia uri={mediaUri(p.uri)!} kind={p.kind === 'video' ? 'video' : 'image'} edit={p.edit ?? null} minAr={d.key === 'feed' || d.key === 'profile' ? 0.8 : 0.5625} play={false}>
            <CanvasText stickers={p.stickers ?? null} play={false} /><CanvasDrawing drawing={p.drawing ?? null} />
          </EditedMedia>
        ) : null}
        <Text style={[T.small, { color: C.inkSoft, marginTop: p.uri ? S.sm : 0 }]}>{$t('app.screens.PublishPreview.media', 'Media')}: {count(photos, $t("app.screens.PublishPreview.photo_one", "photo"), $t("app.screens.PublishPreview.photo_other", "photos"))}, {count(videos, $t("app.screens.PublishPreview.video_one", "video"), $t("app.screens.PublishPreview.video_other", "videos"))}</Text>
        <Text style={[T.body, { color: C.ink, marginTop: S.sm }]} accessibilityRole="text">{(p.text ?? '').toString() || $t('app.screens.PublishPreview.no_text', 'No caption')}</Text>
      </Card>
      {why ? <Text accessibilityRole="alert" style={[T.body, { color: C.danger, marginTop: S.md }]}>{why}</Text>
        : rulesOn ? <Text style={[T.small, { color: C.money, marginTop: S.md }]}>{$t('app.screens.PublishPreview.ok', 'This destination takes this media.')}</Text>
        : <Text style={[T.small, { color: C.inkSoft, marginTop: S.md }]}>{$t('app.screens.PublishPreview.rules_off', 'Destination rules are off right now, so every destination accepts this.')}</Text>}
    </Screen>
  );
}
