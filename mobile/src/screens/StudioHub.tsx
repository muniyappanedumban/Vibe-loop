// Studio hub (STUDIO-029): one place for every creative tool, grouped like the owner's Studio map. Tools that don't exist
// yet are shown as "coming soon" — never as working buttons.
import { t as $t } from '../lib/config';
import { remarkFor } from '../lib/remarks';
import React from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Tag, Section } from '../components/UI';
import { useFeature, useConfig } from '../lib/config';

type Tool = { title: string; sub: string; icon: any; route?: string; soon?: boolean; params?: any; chat?: boolean };
const SOON = <Tag label={$t("app.screens.StudioHub.soon", "SOON")} color={C.inkSoft} bg={C.track} />;

export function StudioHub({ navigation }: any) {
  const live = useConfig(c => (c.cfg.screens as any)?.Live !== false); const store = useFeature('store'); const ads = useFeature('ads'); const adsRemark = useConfig(c => remarkFor(c.cfg.features as any, (c.cfg as any).remarks, { feature: 'ads' }));   // R114
  const sounds = useFeature('sounds'); const captions = useFeature('autoCaptions'); const editorOn = useConfig(c => (c.cfg.screens as any)?.Editor !== false);
  const groups: [string, Tool[]][] = [
    // HGV2-15 Create hub: one place to start anything. Each entry opens the screen that already makes it (no second
    // composer); things whose module isn't built yet say SOON. Admin switches hide a module's entry.
    ['Start something', [
      { title: 'Drop', sub: 'Photo, video, text, poll or carousel post', icon: 'image', route: 'NewPost' },
      { title: 'Blink', sub: 'A 24-hour story', icon: 'spark', route: 'NewPost', params: { mode: 'story' } },
      { title: 'Hush group', sub: 'Pick friends, then share a QR invite from Group info', icon: 'users', route: 'NewChat', chat: true },
      { title: 'Hood', sub: 'A community with rooms and rules', icon: 'users', route: 'CreateTown', chat: true },
      { title: 'Live', sub: 'Go live on Glow', icon: 'live', route: live ? 'Live' : undefined, soon: !live },
      { title: 'Kiosk item', sub: 'Sell a preset, zine or guide', icon: 'shop', route: store ? 'Stash' : undefined, soon: !store },
      { title: 'Ad campaign', sub: !ads && adsRemark ? adsRemark : 'Promote your business on Glow', icon: 'chart', route: ads ? 'BusinessCampaignNew' : undefined, soon: !ads },
      { title: 'Lead form', sub: 'Collect enquiries with consent', icon: 'comment', soon: true },
      { title: 'Job post', sub: 'Hiring on Hush and Glow', icon: 'trophy', soon: true },
      { title: 'Meeting', sub: 'Official meetings and interviews', icon: 'calendar', soon: true },
    ]],
    ['Sounds', [{ title: 'Audio Studio', sub: 'Trending sounds, your recordings, use a sound on your next Drop', icon: 'music', route: sounds ? 'Audio' : undefined, soon: !sounds }]],
    ['Edit', [{ title: 'Cut Room', sub: 'Practice timeline: tracks, split, speed (not yet for your uploads)', icon: 'film', route: editorOn ? 'Editor' : undefined, soon: !editorOn },
              { title: 'New Drop', sub: 'Crop, rotate, 47 lenses incl. festival presets, light, your saved presets', icon: 'image', route: 'NewPost' },
              { title: 'Join clips', sub: 'Trim and stitch 2–10 of your videos into one, on the server', icon: 'film', route: 'JoinClips' },
              { title: 'Studio effects', sub: 'Audiogram, image to motion, freeze frame, lower third, counter', icon: 'film', route: 'StudioFx' }]],
    ['Captions', [{ title: 'Captions', sub: captions ? 'Open one of your video Drops → Edit → Captions' : 'Type captions on your video Drops (Edit → Captions); auto captions are off on this server', icon: 'text' }]],
    ['Memes', [{ title: 'Meme Maker', sub: 'Top and bottom text on your own photo', icon: 'smile', route: 'MemeMaker' }]],
    ['Cinema', [{ title: 'Templates & transitions', sub: 'Genre templates and transitions', icon: 'film', soon: true }]],
    ['Fest & design', [{ title: 'Poster Maker', sub: 'Diwali, Holi, Pongal, Onam, Ugadi, Eid, wedding and birthday — on your photo', icon: 'gift', route: 'PosterMaker' }]],
  ];
  return (
    <Screen>
      <Header title={$t("app.screens.StudioHub.studio", "Studio")} sub={$t("app.screens.StudioHub.everything_you_can_make_or_start", "Everything you can make or start")} />
      {groups.map(([g, tools]) => (
        <Section key={g} title={g}>
          {tools.map(t => <Card key={t.title} style={{ marginBottom: 8 }} onPress={t.route && !t.soon ? () => navigation.navigate(t.route!, t.params) : undefined}>
            <Row icon={t.icon} title={t.title} sub={t.sub} right={t.soon ? SOON : undefined} />
          </Card>)}
        </Section>))}
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.StudioHub.everything_here_uses_original_vibeloop_a", "Everything here uses original VibeLoop assets — no celebrity, film or other-platform material.")}</Text>
    </Screen>
  );
}
