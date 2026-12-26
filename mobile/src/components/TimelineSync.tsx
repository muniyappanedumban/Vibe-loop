// R49: the timeline of a POSTED Glow video of your own, kept on the server: opened, saved, put on the video; pauses and scene changes found there.
// VideoTimeline shows this only for a Drop's id. A Hush clip has none and never gets here.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { Btn, Chip } from './UI';
import { PeakRibbon } from './engines/live27/craft';
import { LENSES } from './Lens';
import { lookName } from './TrueLook';
import { DubPanel } from './DubPanel';
import { teaserClips } from '../lib/teaser';
import { quotesOf, type Quote } from '../lib/quotes';
import { T, S, C } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { flash } from '../lib/flash';
import { hNew, fromServer, toServer, addSuggested, type Hist, type SrvTrack } from '../lib/timeline';

export type Ask = { kind: 'silence' | 'scenes' | 'auto' | 'look' | 'story'; n: number };
/** L1356/L1355/L1364 (autoHighlights, OFF): how lively each second is, numbered parts and the liveliest short clips; from the picture and sound only, no model. */
type Story = { energy: number[]; chapters: { n: number; at: number; until: number }[]; clips: { at: number; until: number; energy: number }[] };
const mmss = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
type Look = { lens: string; why: 'dark' | 'bright' | 'muted' | 'warm' | 'cool' | 'balanced' };
type Srv = { version: number; tracks: SrvTrack[]; render?: string | null; shown: number; seconds: number | null; base?: string | null; captionsNotBurned?: number };
/** Why a look suits this clip, as the server says it. The looks are colour overlays: the words say "suits", never that a look repairs the video. */
const WHY = (): Record<Look['why'], string> => ({ dark: $t("app.components.TimelineSync.why_dark", "suits a dark clip"), bright: $t("app.components.TimelineSync.why_bright", "suits a bright clip"), muted: $t("app.components.TimelineSync.why_muted", "suits soft colours"), warm: $t("app.components.TimelineSync.why_warm", "suits warm light"), cool: $t("app.components.TimelineSync.why_cool", "suits cool light"), balanced: $t("app.components.TimelineSync.why_balanced", "suits this clip") });
const busyState = (r?: string | null) => r === 'queued' || r === 'running';

export function TimelineSync({ id, h, setH, ask, onOpen, onTeaser }: { id: string; h: Hist; setH: (h: Hist) => void; ask: Ask | null; onOpen: () => void; onTeaser?: (url: string) => void }) {
  const path = `/posts/${encodeURIComponent(id)}`; const suggestOn = useConfig(x => (x.cfg.features as any).autoEdits === true); const oneTapOn = useConfig(x => (x.cfg.features as any).autoEditOneTap === true);   // R125 (OFF)
  const lookOn = useConfig(x => (x.cfg.features as any).autoLook === true); const dubOn = useConfig(x => (x.cfg.features as any).autoDub === true);   // R49/R125 dubbing (OFF)
  const [looks, setLooks] = useState<Look[] | null>(null);   // R125 look suggestions (OFF)
  const storyOn = useConfig(x => (x.cfg.features as any).autoHighlights === true); const [story, setStory] = useState<Story | null>(null);
  // L1384 (features.autoTeaser, OFF): the clip picks joined by the existing cutroom job into one short video, then opened as a new Drop
  const teaserOn = useConfig(x => (x.cfg.features as any).autoTeaser === true && (x.cfg.features as any).videoRender === true); const [teaser, setTeaser] = useState<{ status: string; url?: string | null } | null>(null);
  // L1383 (features.autoQuotes, OFF): caption lines spoken in the liveliest parts, exactly as written, to copy or share
  const quotesOn = useConfig(x => (x.cfg.features as any).autoQuotes === true); const [quotes, setQuotes] = useState<Quote[] | null>(null);
  useEffect(() => { if (!quotesOn || !story) return;
    call<{ captions: { text: string; at: number; until?: number | null }[] }>('GET', `${path}/captions`).then(r => { if (alive.current) setQuotes(quotesOf(r.captions ?? [], story.energy)); }, () => {}); }, [quotesOn, story, path]);
  const makeTeaser = (clips: NonNullable<ReturnType<typeof teaserClips>>) => run(async () => {
    const j = await call<{ id: string; status: string }>('POST', '/cutroom/jobs', { clips }); if (!alive.current) return; setTeaser({ status: j.status });
    for (let i = 0; i < 100 && alive.current; i++) {      // up to about 5 minutes; leaving the screen stops asking, the job goes on
      await new Promise(r => setTimeout(r, 3000)); if (!alive.current) return;
      const s = await call<{ status: string; mediaUrl?: string | null; error?: string | null }>('GET', `/cutroom/jobs/${encodeURIComponent(j.id)}`).catch(() => null); if (!s || !alive.current) continue;
      if (s.status === 'queued' || s.status === 'running') continue;
      setTeaser({ status: s.status, url: s.mediaUrl }); if (s.status !== 'done') setMsg(s.error || $t("app.components.TimelineSync.did_not_work", "That didn't work. Try again.")); return;
    }
  });
  const [srv, setSrv] = useState<Srv | null>(null); const [saved, setSaved] = useState<Hist['now'] | null>(null); const [busy, setBusy] = useState(false); const [finding, setFinding] = useState(false); const [msg, setMsg] = useState('');
  const [newer, setNewer] = useState(false); const alive = useRef(true); const latest = useRef(h); latest.current = h;
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const load = useCallback(async () => {
    setBusy(true); setMsg('');
    try {
      const s = await call<Srv>('GET', `${path}/timeline`); if (!alive.current) return;
      if (!s.seconds) { setMsg($t("app.components.TimelineSync.no_length", "This video can't be edited yet: its length isn't known.")); return; }
      const d = fromServer(s.tracks, s.seconds), o = hNew(d.duration, d.els), opened = { ...o, now: { ...o.now, posted: true } };
      setSrv(s); setH(opened); setSaved(opened.now); setNewer(false); onOpen();
    } catch (e: any) { if (alive.current) setMsg(e.message ?? $t("app.components.TimelineSync.could_not_open", "Could not open this video's timeline")); } finally { if (alive.current) setBusy(false); }
  }, [path, setH, onOpen]);
  useEffect(() => { load(); }, [id]);   // eslint-disable-line react-hooks/exhaustive-deps
  const dirty = !!srv && saved !== h.now;
  // leaving with unsaved changes keeps them: the server holds the last 20 versions, so nothing older is lost either
  const left = useRef<(() => void) | null>(null);
  left.current = dirty && !newer && !busy ? () => { const body = { version: srv!.version, tracks: toServer(h.now, srv!.tracks) };
    const put = (again: boolean): void => { call('PUT', `${path}/timeline`, body).then(() => { if (again) flash($t('app.components.TimelineSync.saved', 'Saved')); }, (e: any) => { if (e?.status === 404) return;      // said wherever the person is by then; one tap tries again
      if (e?.status === 409) flash($t('app.components.TimelineSync.left_newer', 'This video was also edited on another phone, so your last changes were not saved.'), 'err');
      else flash($t('app.components.TimelineSync.left_not_saved', 'Your changes to the video were not saved.'), 'err', () => put(true), $t('app.components.UI.try_again', 'Try again')); }); };
    put(false); } : null;
  useEffect(() => () => left.current?.(), []);
  // while the video is being made: how far it is, until it is done or the screen closes
  const making = busyState(srv?.render);
  useEffect(() => {
    if (!making) return; const t = setInterval(() => { call<Srv>('GET', `${path}/timeline`).then(s => { if (alive.current) setSrv(x => (x ? { ...x, render: s.render, shown: s.shown, captionsNotBurned: s.captionsNotBurned } : x)); }, () => {}); }, 5000);
    return () => clearInterval(t);
  }, [making, path]);
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); setMsg(''); try { await f(); } catch (e: any) { if (alive.current) { setMsg(e.message ?? $t("app.components.TimelineSync.did_not_work", "That didn't work. Try again.")); } } finally { if (alive.current) setBusy(false); } };
  const save = async (): Promise<number> => {
    if (!srv) return 0; if (!dirty && srv.version) return srv.version; const now = h.now;
    try {
      const tracks = toServer(now, srv.tracks); const r = await call<Srv>('PUT', `${path}/timeline`, { version: srv.version, tracks });
      if (alive.current) { setSrv(x => (x ? { ...x, version: r.version, tracks: r.tracks } : x)); setSaved(now); } return r.version;
    } catch (e: any) { if (e?.status === 409 && alive.current) setNewer(true); throw e; }
  };
  const put = () => run(async () => { const v = await save(); const s = await call<Srv>('POST', `${path}/timeline/render`, { version: v }); if (alive.current) setSrv(x => (x ? { ...x, render: s.render, shown: s.shown, captionsNotBurned: s.captionsNotBurned } : x)); });
  const find = async (kind: Ask['kind']) => {   // up to 3 minutes: editing and saving go on meanwhile
    if (finding) return; setFinding(true); setMsg($t("app.components.TimelineSync.looking", "Looking through the video…"));
    try { await look(kind); } catch (e: any) { if (alive.current) setMsg(e.message ?? $t("app.components.TimelineSync.did_not_work", "That didn't work. Try again.")); } finally { if (alive.current) setFinding(false); }
  };
  const look = async (kind: Ask['kind']) => {
    await call('POST', `${path}/suggest`, { kind });
    for (let i = 0; i < 60 && alive.current; i++) {
      await new Promise(r => setTimeout(r, 3000)); if (!alive.current) return;
      const r = await call<any>('GET', `${path}/suggest`); if (busyState(r.status)) continue;
      if (!alive.current) return; if (r.status !== 'done') { setMsg(r.error || $t("app.components.TimelineSync.did_not_work", "That didn't work. Try again.")); return; }
      if (kind === 'story') { const st: Story = { energy: r.energy ?? [], chapters: r.chapters ?? [], clips: r.clips ?? [] }; setStory(st); setMsg(st.clips.length || st.chapters.length ? $t("app.components.TimelineSync.story_found", "Tap a clip to mark it on the timeline.") : $t("app.components.TimelineSync.nothing_found", "Nothing found in this video.")); return; }
      if (kind === 'look') { const ls: Look[] = (r.looks ?? []).filter((l: Look) => LENSES.some(x => x.key === l.lens)); setLooks(ls); setMsg(ls.length ? $t("app.components.TimelineSync.looks_pick", "Tap one to use it on this video. Pick another any time.") : $t("app.components.TimelineSync.nothing_found", "Nothing found in this video.")); return; }
      const plan = kind === 'auto' ? r.plan : null;   // R125: one plan: pauses worth cutting, scene splits moved onto the beat
      const a = addSuggested(latest.current, (plan ?? r).cuts ?? [], (plan ?? r).splits ?? []); setH(a.h);
      if (plan && a.n && plan.onBeat) { setMsg(`${a.n} ${$t("app.components.TimelineSync.added", "added to the timeline. Undo takes them all out.")} ${plan.onBeat} ${$t("app.components.TimelineSync.on_the_beat", "scene changes moved onto the beat.")}`); return; }
      setMsg(a.n ? `${a.n} ${$t("app.components.TimelineSync.added", "added to the timeline. Undo takes them all out.")}` : $t("app.components.TimelineSync.nothing_found", "Nothing found in this video.")); return;
    }
    if (alive.current) setMsg($t("app.components.TimelineSync.still_looking", "This is taking long. Try again in a few minutes."));
  };
  useEffect(() => { if (ask && srv) { if (suggestOn) find(ask.kind); else setMsg($t("app.components.TimelineSync.pauses_off", "Finding pauses is turned off by LoopVib.")); } }, [ask?.n]);   // eslint-disable-line react-hooks/exhaustive-deps
  const markClip = (c: { at: number; until: number }) => { const a = addSuggested(latest.current, [], [c.at, c.until]); setH(a.h); setMsg(a.n ? $t("app.components.TimelineSync.clip_marked", "Marked on the timeline. Undo takes it out.") : $t("app.components.TimelineSync.clip_there", "Already marked.")); };
  if (!srv) return <View style={{ marginTop: S.md }}><Text style={T.small}>{msg || $t("app.components.TimelineSync.opening", "Opening the saved timeline…")}</Text>{msg ? <Btn small kind="ghost" title={$t("app.components.TimelineSync.try_again", "Try again")} disabled={busy} onPress={load} /> : null}</View>;
  return <View testID="timeline-sync" style={{ marginTop: S.md, gap: S.sm }}>
    {suggestOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {storyOn ? <Btn small kind="ghost" title={$t("app.components.TimelineSync.find_highlights", "Find highlights")} disabled={finding} onPress={() => find('story')} /> : null}
      {lookOn ? <Btn small kind="ghost" title={$t("app.components.TimelineSync.suggest_look", "Suggest a look")} disabled={finding} onPress={() => find('look')} /> : null}
      {oneTapOn ? <Btn small title={$t("app.components.TimelineSync.edit_for_me", "Edit for me")} icon="spark" disabled={finding} onPress={() => find('auto')} /> : null}
      <Btn small kind="ghost" title={$t("app.components.TimelineSync.find_pauses", "Find pauses")} disabled={finding} onPress={() => find('silence')} />
      <Btn small kind="ghost" title={$t("app.components.TimelineSync.find_scenes", "Find scene changes")} disabled={finding} onPress={() => find('scenes')} />
    </View> : null}
    {suggestOn && dubOn ? <DubPanel path={path} /> : null}
    {storyOn && story ? <View style={{ gap: S.xs }}><PeakRibbon energy={story.energy} clips={story.clips} mark={markClip} />
      {story.energy.length ? <View accessibilityLabel={$t("app.components.TimelineSync.energy_label", "How lively each part of the video is")} style={{ flexDirection: 'row', alignItems: 'flex-end', height: 32, gap: 1 }}>
        {story.energy.filter((_, i) => i % Math.max(1, Math.ceil(story.energy.length / 60)) === 0).map((x, i) => <View key={i} style={{ flex: 1, height: Math.max(2, Math.round(x * 32)), backgroundColor: C.pink, borderRadius: 1 }} />)}
      </View> : null}
      {story.clips.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{story.clips.map(c => <Chip key={c.at} label={`${$t("app.components.TimelineSync.clip", "Clip")} ${mmss(c.at)}–${mmss(c.until)}`} onPress={() => markClip(c)} />)}</View> : null}
      {(() => { const tc = teaserOn && srv.base ? teaserClips(story.clips, srv.base) : null; if (!tc) return null;
        return teaser?.status === 'done' && teaser.url ? <Btn small title={$t("app.components.TimelineSync.post_teaser", "Post the teaser")} onPress={() => onTeaser?.(teaser.url!)} />
          : <Btn small kind="ghost" title={teaser && (teaser.status === 'queued' || teaser.status === 'running') ? $t("app.components.TimelineSync.making_teaser", "Making the teaser…") : $t("app.components.TimelineSync.make_teaser", "Make a teaser")} disabled={busy || teaser?.status === 'queued' || teaser?.status === 'running'} onPress={() => makeTeaser(tc)} />; })()}
      {quotesOn && quotes ? (quotes.length ? quotes.map(q => <Text key={q.at} style={T.small} selectable>{`“${q.text}”  ${mmss(q.at)}`}</Text>)
        : <Text style={T.small}>{$t("app.components.TimelineSync.no_quotes", "No quotes yet: add captions to this video first.")}</Text>) : null}
      {story.chapters.map(c => <Text key={c.n} style={T.small}>{`${$t("app.components.TimelineSync.part", "Part")} ${c.n}  ${mmss(c.at)}–${mmss(c.until)}`}</Text>)}
    </View> : null}
    {lookOn && looks?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{looks.map(l => <Chip key={l.lens} label={`${lookName(l.lens, LENSES.find(x => x.key === l.lens)!.name)} · ${WHY()[l.why]}`} onPress={() => run(async () => { await call('PATCH', path, { lens: l.lens }); if (alive.current) { setLooks(null); setMsg($t("app.components.TimelineSync.look_set", "Look changed. Suggest again to pick another.")); } })} />)}</View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      <Btn small kind="ghost" title={$t("app.components.TimelineSync.save", "Save")} disabled={busy || !dirty} onPress={() => run(async () => { await save(); })} />
      <Btn small title={making ? $t("app.components.TimelineSync.making", "Making the video…") : $t("app.components.TimelineSync.put_on_video", "Put on the video")} disabled={busy || making || (!dirty && srv.shown === srv.version)} onPress={put} />
    </View>
    <Text style={T.small} accessibilityLiveRegion="polite">{msg || (making ? $t("app.components.TimelineSync.making_sub", "People see the old video until the new one is ready.")
      : srv.render === 'failed' ? $t("app.components.TimelineSync.failed", "The video couldn't be made. The old one is still shown.")
      : $t("app.components.TimelineSync.what_shows", "Cuts, captions and music with a file go on the video. The rest stays in this edit."))}</Text>
    {(srv.captionsNotBurned ?? 0) > 0 ? <Text style={T.small}>{$t("app.components.TimelineSync.captions_not_burned", "Some captions are only in the subtitle file")}</Text> : null}
    {newer ? <Btn small kind="ghost" title={$t("app.components.TimelineSync.open_newer", "Open the newer one (drops your changes here)")} disabled={busy} onPress={load} /> : null}
  </View>;
}
