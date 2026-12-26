// Studio hub (STUDIO-029): one place for every creative tool, grouped like the owner's Studio map. Only tools that open
// are shown (R151): one that is switched off or not built is left out, and so is a group with nothing in it.
import { AlsoHere } from '../components/AlsoHere';
import { HubTiles } from '../components/HubTiles';
import { usePayShown } from '../lib/payShown';
import { Ev } from '../lib/motionEvent';
import { t as $t } from '../lib/config';
import { remarkFor } from '../lib/remarks';
import React, { useEffect, useState } from 'react';
import { call } from '../lib/api';
import { Platform, View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Section } from '../components/UI';
import { useFeature, useConfig, useSwitch } from '../lib/config';
import { offered } from '../lib/faceLens';
import { useLens30 } from '../lib/lensList';
import { OPT_IN_ROUTES, sectionOn } from '../lib/sectionSwitches';
import { HandyRow } from '../handy/Row';
import { LIVE } from '../lib/liveEngines.data';
const LIVE_PAGES = (own => Object.keys(LIVE).filter(k => own.has(k)))(new Set((OPT_IN_ROUTES.Engines?.[0] ?? '').split('|')));   // those that work only inside a chat or a card open no page
const sectionFlag = (f: Record<string, unknown> | undefined, k: string) => f?.[k] === true;

type Tool = { title: string; sub: string; icon: any; route?: string; params?: any; chat?: boolean; /** shown without opening anything: a hint, or the admin's remark */ note?: boolean };

export function StudioHub({ navigation }: any) {
  const live = useConfig(c => (c.cfg.screens as any)?.Live !== false); const sells = usePayShown('product'), store = useFeature('store') && sells; const ads = useFeature('ads'); const adsRemark = useConfig(c => remarkFor(c.cfg.features as any, (c.cfg as any).remarks, { feature: 'ads' }));   // R114
  const sounds = useFeature('sounds'); const captions = useFeature('autoCaptions'); const toolsOn = useConfig(c => (c.cfg.features as any).studioJobs === true); const [made, setMade] = useState(false);   // the row shows only when the server can really make files
  useEffect(() => { let on = true; if (toolsOn) call<{ ready: boolean; tools: object }>('GET', '/studio/tools').then(r => { if (on) setMade(r.ready && Object.keys(r.tools ?? {}).length > 0); }).catch(() => {}); return () => { on = false; }; }, [toolsOn]);
  const tools = toolsOn && made;
  const fromLink = useFeature('makerFromLink'); const designOn = useFeature('designMaker'); const storyOn = useFeature('storyMaker'); const photoOn = useFeature('photoMaker'); const styleOn = useFeature('myStyle'); const adpicOn = useFeature('adPictures'); const sitesOn = useFeature('sites');
  const lightOn = useConfig(x => (x.cfg.features as any).photoLight === true), splitOn = useConfig(x => (x.cfg.features as any).swipeSplit === true);
  const films = useConfig(c => (c.cfg.features as any).studioProjects === true); const ready = useConfig(c => (c.cfg.features as any).studioTemplates === true);
  const library = useConfig(c => sectionOn('MediaLibrary', c.cfg.features as any)); const tints = useConfig(c => Platform.OS !== 'web' && sectionOn('FaceTints', c.cfg.features as any) && offered(c.cfg.features).length > 0); const lenses = useLens30().length > 0 && Platform.OS !== 'web'; const booth = useSwitch('photoBooth'), collage = useSwitch('autoCollage'), mirror = useSwitch('mirrorLens'), bounce = useSwitch('bounceClip'); const livePics = useConfig(c => sectionOn('Engines', c.cfg.features as any) && LIVE_PAGES.some(k => sectionFlag(c.cfg.features as any, k)));
  const groups: [string, Tool[]][] = [
    // HGV2-15 Create hub: one place to start anything. Each entry opens the screen that already makes it (no second
    // composer). Admin switches hide a module's entry.
    ['Start something', [
      { title: 'Post', sub: 'Photo, video, text, poll or carousel post', icon: 'image', route: 'NewPost' },
      { title: 'Story', sub: 'A photo or video for 24 hours', icon: 'spark', route: 'NewPost', params: { mode: 'story' } },
      { title: 'Hush group', sub: 'Pick friends, then share a QR invite from Group info', icon: 'users', route: 'NewChat', chat: true },
      { title: 'Local group', sub: 'A community with rooms and rules', icon: 'users', route: 'CreateTown', chat: true },
      { title: 'Live', sub: 'Go live on Glow', icon: 'live', route: live ? 'Live' : undefined },
      { title: 'Shop item', sub: 'Sell a preset, zine or guide', icon: 'shop', route: store ? 'Stash' : undefined },
      { title: 'Ad campaign', sub: !ads && adsRemark ? adsRemark : 'Promote your business on Glow', icon: 'chart', route: ads ? 'BusinessCampaignNew' : undefined, note: !ads && !!adsRemark },
    ]],
    ['Sounds', [{ title: 'Audio Studio', sub: 'Trending sounds, your recordings, use a sound on your next post', icon: 'music', route: sounds ? 'Audio' : undefined }]],
    ['Edit', [{ title: 'New post', sub: 'Crop, rotate, filters, light, your saved presets', icon: 'image', route: 'NewPost' },
              { title: $t('app.screens.PhotoWork.light', 'Light and colour'), sub: $t('app.screens.StudioHub.light_sub', 'Exposure, contrast, highlights, shadows and warmth of a photo'), icon: 'bulb', route: lightOn ? 'PhotoLight' : undefined },
              { title: $t('app.screens.PhotoWork.split', 'One picture across slides'), sub: $t('app.screens.StudioHub.split_sub', 'Cut a wide photo into slides that go on from one to the next'), icon: 'layers', route: splitOn ? 'SwipeSplit' : undefined },
              { title: $t('app.screens.StudioHub.films', 'Make a video'), sub: $t('app.screens.StudioHub.films_sub', 'Cut, words, music and colour in one place. Saved as you work'), icon: 'film', route: films ? 'StudioEditor' : undefined },
              { title: $t('app.screens.StudioTemplates.title', 'Ready-made films'), sub: $t('app.screens.StudioHub.ready_sub', 'Add your clips and words to a film that is ready'), icon: 'film', route: films && ready ? 'StudioTemplates' : undefined },
              { title: 'Join clips', sub: 'Trim and join 2–10 of your videos into one', icon: 'film', route: 'JoinClips' },
              { title: $t('app.screens.Engines.booth', 'Photo booth'), sub: $t('app.screens.Engines.booth_sub', 'A strip of photos with your words on it'), icon: 'camera', route: booth ? 'Engines' : undefined, params: { kind: 'photoBooth' } },
              { title: $t('app.screens.Engines.collage', 'Collage'), sub: $t('app.screens.Engines.collage_sub', 'Your photos laid out by themselves'), icon: 'layers', route: collage ? 'Engines' : undefined, params: { kind: 'autoCollage' } },
              { title: $t('app.screens.Engines.mirror', 'Mirror lens'), sub: $t('app.screens.Engines.mirror_sub', 'A photo folded into a turning pattern'), icon: 'image', route: mirror ? 'Engines' : undefined, params: { kind: 'mirrorLens' } },
              { title: $t('app.screens.Engines.title', 'Fun with photos and friends'), sub: $t('app.screens.StudioHub.live_all_sub', 'Small things to make and play'), icon: 'image', route: livePics ? 'Engines' : undefined },
              { title: $t('app.screens.StudioFx.bounce', 'Bounce clip'), sub: $t('app.screens.StudioHub.bounce_sub', 'A short clip that plays forward and back, with a trail'), icon: 'film', route: bounce ? 'StudioFx' : undefined, params: { op: 'boomerang' } },
              { title: 'Studio effects', sub: 'Audiogram, image to motion, freeze frame, lower third, counter', icon: 'film', route: 'StudioFx' },
              { title: 'Studio tools', sub: 'Save in another quality or format, cut a video or a sound', icon: 'film', route: tools ? 'StudioTools' : undefined },
              { title: $t('app.screens.MediaLibrary.title', 'Media library'), sub: $t('app.screens.StudioHub.library_sub', 'What you made, received and saved'), icon: 'archive', route: library ? 'MediaLibrary' : undefined },
              lenses ? { title: $t('app.screens.LensCamera.title', 'Face lenses'), sub: $t('app.screens.StudioHub.lenses_sub', 'Moving lenses that follow your face, on the camera or on a photo'), icon: 'smile', route: 'FaceTints' }
                : { title: $t('app.screens.FaceTints.title', 'Face tints'), sub: $t('app.screens.StudioHub.tints_sub', 'Try drawn looks that follow your face'), icon: 'smile', route: tints ? 'FaceTints' : undefined }]],
    ['Captions', [{ title: 'Captions', sub: captions ? 'Open one of your video posts → Edit → Captions' : 'Type captions on your video posts: Edit → Captions', icon: 'text', note: true }]],
    ['Memes', [{ title: 'Meme Maker', sub: 'Top and bottom text on your own photo', icon: 'smile', route: 'MemeMaker' }]],
    ['Fest & design', [{ title: 'Make from a link', sub: 'Paste a link and make your own design or story about it', icon: 'link', route: fromLink && (designOn || storyOn) ? 'MakerLink' : undefined, params: { tool: designOn ? 'design' : 'story' } },
      { title: 'Design maker', sub: 'Resume, invitation, visiting card or photo card from your words. Picture or PDF', icon: 'text', route: designOn ? 'DesignMaker' : undefined },
      { title: $t('app.screens.Sites.title', 'LoopVib Sites'), sub: $t('app.screens.StudioHub.sites_sub', 'Resume website, business site, link page, visiting or ID card, with a link and QR'), icon: 'link', route: sitesOn ? 'Sites' : undefined },
      { title: 'Photo Maker', sub: 'Your photo as a comic, sketch, film still, quote or card', icon: 'image', route: photoOn ? 'PhotoMaker' : undefined },
      { title: 'My Style', sub: "Colours that suit you, a week's dress plan and hair ideas from your own photo", icon: 'user', route: styleOn ? 'MyStyle' : undefined },
      { title: $t('app.screens.AdPictures.title', 'Ad pictures'), sub: $t('app.screens.AdPictures.door', 'One sentence and a photo become ready ads, also moving ones'), icon: 'spark', route: adpicOn ? 'AdPictures' : undefined },
      { title: 'Story maker', sub: 'Your own words as slides, pictures or a video', icon: 'layers', route: storyOn ? 'StoryMaker' : undefined },
      { title: 'Poster Maker', sub: 'Diwali, Holi, Pongal, Onam, Ugadi, Eid, wedding and birthday — on your photo', icon: 'gift', route: 'PosterMaker' }]],
  ];
  const looped = useSwitch('loopLook');
  const shown = groups.map(([g, tools]) => [g, tools.filter(t => t.route || t.note)] as [string, Tool[]]).filter(([, tools]) => tools.length);
  return (
    <Screen>
      <Header title={$t("app.screens.StudioHub.studio", "Studio")} sub={$t("app.screens.StudioHub.everything_you_can_make_or_start", "Everything you can make or start")} />
      {shown.map(([g, tools]) => (
        <Section key={g} title={g}>
          {looped && tools.every(t => t.route) ? <HubTiles doors={tools.map(t => ({ key: t.title, icon: t.icon, title: t.title, sub: t.sub, open: () => navigation.navigate(t.route!, t.params) }))}><></></HubTiles> : tools.map(t => <Card key={t.title} style={{ marginBottom: 8 }} onPress={t.route ? () => navigation.navigate(t.route!, t.params) : undefined}>
            {g === 'Start something' ? <Ev motionKey="glow.create_menu" kind="fan"><Row icon={t.icon} title={t.title} sub={t.sub} /></Ev> : <Row icon={t.icon} title={t.title} sub={t.sub} />}
          </Card>)}
        </Section>))}
      <AlsoHere routes={['AskOrShare', 'CreateHub']} navigation={navigation} />
      <HandyRow sec="make" ids={['best-group-photo', 'how-big-can-i-print-it', 'rhyme-finder', 'even-headline']} navigation={navigation} />
    </Screen>
  );
}
