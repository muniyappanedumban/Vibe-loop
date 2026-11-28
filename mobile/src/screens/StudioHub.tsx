// Studio hub (STUDIO-029): one place for every creative tool, grouped like the owner's Studio map. Tools that don't exist
// yet are shown as "coming soon" — never as working buttons.
import React from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Tag, Section } from '../components/UI';
import { useFeature, useConfig } from '../lib/config';

type Tool = { title: string; sub: string; icon: any; route?: string; soon?: boolean };
const SOON = <Tag label="SOON" color={C.inkSoft} bg={C.track} />;

export function StudioHub({ navigation }: any) {
  const sounds = useFeature('sounds'); const captions = useFeature('autoCaptions'); const editorOn = useConfig(c => (c.cfg.screens as any)?.Editor !== false);
  const groups: [string, Tool[]][] = [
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
      <Header title="Studio" sub="Everything you can make" />
      {groups.map(([g, tools]) => (
        <Section key={g} title={g}>
          {tools.map(t => <Card key={t.title} style={{ marginBottom: 8 }} onPress={t.route && !t.soon ? () => navigation.navigate(t.route!) : undefined}>
            <Row icon={t.icon} title={t.title} sub={t.sub} right={t.soon ? SOON : undefined} />
          </Card>)}
        </Section>))}
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>Everything here uses original VibeLoop assets — no celebrity, film or other-platform material.</Text>
    </Screen>
  );
}
