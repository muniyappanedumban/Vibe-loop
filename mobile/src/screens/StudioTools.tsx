// Studio tools (R130/R132 screens 66-69): save a video in a chosen quality and format, take the sound out of a video, cut a video or a sound.
// The server makes the new file (backend studio_jobs.py); the original is never changed. Strict OFF: features.studioJobs.
import { Ev } from '../lib/motionEvent';
import { EmptyArt } from '../components/EmptyArt';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Linking, Platform, Share, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, Screen, Section, Toggle, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { TrimBar } from '../components/TrimBar';
import { mediaUri } from '../components/AudioPlayer';
import InAppVideo from '../components/InAppVideo';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { pickMedia } from '../lib/media';
import { saveUrlToGallery } from '../lib/gallery';
import { uploadMedia } from '../lib/uploads';
import { ColourPart, PhotosPart, MoodsPart } from '../components/StudioMore';
import { MadeVoice, OtherLang, type Made } from '../components/MadeVoice';
import { asksQuality, ofPhotos, photoBodies, clock, firstPicks, isCut, isVideo, jobBody, needsVideo, nextAsk, problem, seconds, soundBody, TOOL_IDS, waits, type Picks, type Src, type Photo, type StudioJob, type ToolId, type Tools } from '../lib/studioTools';

const name = (t: string) => ({ export: $t("app.screens.StudioTools.save_video", "Save a video"), convert_audio: $t("app.screens.StudioTools.sound_from_video", "Sound from a video"),
  cut_video: $t("app.screens.StudioTools.cut_video", "Cut a video"), cut_audio: $t("app.screens.StudioTools.cut_sound", "Cut a sound"), photos: $t("app.screens.StudioTools.photos", "Photos from a video"),
  colour: $t("app.screens.StudioTools.colour", "Video colour"), shrink: $t("app.screens.StudioTools.shrink", "Make a video smaller"), gif: $t("app.screens.StudioTools.gif", "Video to moving picture"), photo_change: $t("app.screens.StudioTools.photo_change", "Change or shrink photos"), photos_pdf: $t("app.screens.StudioTools.photos_pdf", "Photos to one PDF"), tts: $t("app.screens.StudioTools.tts", "Words to voice") } as Record<string, string>)[t] ?? $t("app.screens.StudioTools.studio_file", "Studio file");
const says = (j: StudioJob) => j.status === 'done' ? $t("app.screens.StudioTools.ready", "Ready") : j.status === 'failed' ? j.error ?? $t("app.screens.StudioTools.not_made", "It couldn't be made. Please try again.")
  : j.status === 'running' ? $t("app.screens.StudioTools.being_made", "Being made") : $t("app.screens.StudioTools.waiting", "Waiting its turn");
const cutName = (c: Picks['cut']) => ({ keep: $t("app.screens.StudioTools.keep", "Keep this part"), remove: $t("app.screens.StudioTools.remove", "Remove this part"), split: $t("app.screens.StudioTools.split", "Split into parts"), silence: $t("app.screens.StudioTools.cut_silence", "Cut silence") })[c];
const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 } as const;

export function StudioTools() {
  const on = useConfig(c => (c.cfg.features as any).studioJobs === true);
  const me = useSession(s => s.activeId);      // another account starts with a fresh page
  return on ? <Open key={me ?? ''} /> : <Screen><Header title={$t("app.screens.StudioTools.title", "Studio tools")} /><OffNote text={$t("app.screens.StudioTools.off", "Studio tools are switched off right now.")} of={['studioJobs']} /></Screen>;
}

function Time({ label, value, onSet }: { label: string; value: number; onSet: (n: number) => void }) {
  const [v, setV] = useState(clock(value)); useEffect(() => setV(clock(value)), [value]);
  const done = () => { const n = seconds(v); if (n === null) setV(clock(value)); else onSet(n); };
  return <View style={{ flex: 1 }}><Field label={label} value={v} onChangeText={setV} onBlur={done} onSubmitEditing={done} keyboardType="numbers-and-punctuation" maxLength={10} /></View>;
}

function VoicePart({ onMade }: { onMade: () => void }) {
  const [text, setText] = useState(''), [made, setMade] = useState<Made | null>(null);
  return <View style={{ marginTop: S.md, gap: 8 }}><Field label={$t("app.screens.StudioTools.words", "Words to read aloud")} value={text} onChangeText={setText} multiline maxLength={5000} /><OtherLang text={text} onText={setText} /><MadeVoice text={text} made={made} onVoice={v => { setMade(v); if (v) onMade(); }} /></View>;
}

function Open() {
  const ads = useConfig(c => (c.cfg.features as any).adsManager === true && (c.cfg.features as any)['adworks.studioCreatives'] === true);      // R132 screen 74
  const { toast, show } = useToast(); const [info, setInfo] = useState<Tools | null>(null); const [bad, setBad] = useState(''); const [again, setAgain] = useState(0);
  const [playing, setPlaying] = useState<{ uri: string; title: string } | null>(null);
  const [tool, setTool] = useState<ToolId>('export'); const [src, setSrc] = useState<Src | null>(null); const [p, setP] = useState<Picks | null>(null); const [photos, setPhotos] = useState<Photo[]>([]);
  const [busy, setBusy] = useState(''); const lock = useRef(false); const [shown, setShown] = useState(20); const [jobs, setJobs] = useState<StudioJob[] | null>(null);
  const here = useRef(true); useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);
  const fail = (e: any) => { if (here.current) show(e?.message ?? $t("app.screens.StudioTools.did_not_work", "That didn't work. Try again."), 'err'); };
  const list = useCallback(() => call<{ items: StudioJob[] }>('GET', '/studio/jobs').then(r => { if (here.current) setJobs(r.items); }), []);
  useEffect(() => {
    let live = true; setBad('');
    call<Tools>('GET', '/studio/tools').then(r => { if (!live) return; setInfo(r); setTool(x => (r.tools[x] ? x : TOOL_IDS.find(i => r.tools[i]) ?? x)); }, e => { if (live) setBad(e?.message ?? ' '); });
    list().catch(() => {}); return () => { live = false; };
  }, [again]);
  const asked = useRef(0); const open = !!jobs?.some(waits);
  useEffect(() => { if (!open) { asked.current = 0; return; } const t = setTimeout(() => { list().catch(() => { if (here.current) setJobs(x => (x ? [...x] : x)); }); }, nextAsk(asked.current++) * 1000); return () => clearTimeout(t); }, [jobs, open]);

  const can = info?.tools[tool];
  const choose = (t: ToolId) => { if (lock.current || t === tool) return; setTool(t); setSrc(null); setPhotos([]); setP(t && info?.tools[t] && ofPhotos(t) ? firstPicks(info.tools[t]!, info, 0) : null); };
  /** One thing at a time, also for two taps in the same moment. */
  const run = async (what: string, f: () => Promise<void>) => { if (lock.current) return; lock.current = true; setBusy(what); try { await f(); } catch (e) { fail(e); } finally { lock.current = false; if (here.current) setBusy(''); } };
  const pick = () => run($t("app.screens.StudioTools.uploading", "Uploading"), async () => {
    let m: { uri: string; mime: string; name: string } | null = null;
    if (needsVideo(tool)) m = await pickMedia('gallery', 'videos');
    else { const r = await require('expo-document-picker').getDocumentAsync({ type: 'audio/*', copyToCacheDirectory: true, multiple: false }); const a = r.canceled ? null : r.assets[0]; if (a) m = { uri: a.uri, mime: a.mimeType ?? 'audio/mp4', name: a.name }; }
    if (!m || !here.current || !info || !can) return;
    const up = await uploadMedia(m.uri, m.mime, m.name, x => { if (here.current) setBusy(`${$t("app.screens.StudioTools.uploading", "Uploading")} ${Math.round(x * 100)}%`); }); if (!here.current) return;
    const s = { url: up.url, name: m.name, dur: Number(up.durationSec) || 0 }; setSrc(s); setP(firstPicks(can, info, s.dur));
  });
  const start = () => run($t("app.screens.StudioTools.starting", "Starting"), async () => {
    if (ofPhotos(tool)) { for (const b of photoBodies(tool, photos, p!)) await call('POST', '/studio/jobs', b); if (!here.current) return; setPhotos([]); show($t("app.screens.StudioTools.started", "Started. You can leave this page; the file waits below.")); asked.current = 0; await list().catch(() => {}); return; }
    await call('POST', '/studio/jobs', jobBody(tool, src!, p!));
    const also = tool === 'export' && p!.sound ? soundBody(src!, info!) : null; let no = '';
    if (!here.current) return;
    if (also) await call('POST', '/studio/jobs', also).catch(e => { no = e?.message || $t("app.screens.StudioTools.did_not_work", "That didn't work. Try again."); });
    if (!here.current) return;
    if (no) show(`${$t("app.screens.StudioTools.sound_not_started", "The video has started, but its sound hasn't:")} ${no}`, 'err');
    else show($t("app.screens.StudioTools.started", "Started. You can leave this page; the file waits below.")); asked.current = 0; await list().catch(() => {});
  });
  const ready = async (j: StudioJob) => { const r = await call<StudioJob>('GET', `/studio/jobs/${encodeURIComponent(j.id)}`); if (!here.current) return null;
    if (!r.view) show($t("app.screens.StudioTools.still_checked", "This file is still being checked. Try again in a moment."), 'err'); return r.view ? mediaUri(r.view) : null; };
  const play = (j: StudioJob) => run($t("app.screens.StudioTools.opening", "Opening"), async () => { const uri = await ready(j); if (uri) setPlaying({ uri, title: name(j.type) }); });
  // Videos and photos go to the phone's gallery; a sound can't live there, so the phone's own share sheet (Save to Files) or the browser takes it.
  const save = (j: StudioJob) => run($t("app.screens.StudioTools.saving", "Saving"), async () => { const uri = await ready(j); if (!uri) return;
    const ext = /\.(\w{2,4})(\?|$)/.exec(uri)?.[1] ?? 'mp4', file = `loopvib-${j.id}.${ext}`;
    if (!/^(m4a|aac|mp3|wav|ogg|pdf)$/i.test(ext)) { if (await saveUrlToGallery(uri, file) === 'gallery') show($t("app.screens.StudioTools.saved", "Saved to your phone")); }
    else if (Platform.OS === 'ios') { const F: any = await import('expo-file-system/legacy'); const out = await F.downloadAsync(uri, F.cacheDirectory + file); if (out.status >= 400) throw new Error($t("app.screens.StudioTools.did_not_work", "That didn't work. Try again.")); await Share.share({ url: out.uri }); }
    else await Linking.openURL(uri); });
  const set = (x: Partial<Picks>) => setP(v => (v ? { ...v, ...x } : v));
  const why = p && info ? problem(tool, src, p, info.maxSec) : 'file';
  const whyText = !src ? '' : why === 'long' ? $t("app.screens.StudioTools.too_long", "This file is longer than 2 hours.") : why === 'time' ? $t("app.screens.StudioTools.bad_time", "The start must come before the end, and the end inside the file.")
    : why === 'plain' ? $t("app.screens.StudioTools.change_first", "Change the colour first.") : why === 'gif' ? $t("app.screens.StudioTools.gif_time", "Choose up to 15 seconds.") : why === 'every' ? $t("app.screens.StudioTools.every_time", "The video must be longer than one part, and not longer than 20 parts.") : why === 'all' ? $t("app.screens.StudioTools.leave_second", "Leave at least a second.") : why === 'quality' ? $t("app.screens.StudioTools.no_quality", "No quality is open to you right now.") : why === 'length' ? $t("app.screens.StudioTools.no_length", "The length of this file isn't known, so it can't be split.") : why === 'short' ? $t("app.screens.StudioTools.too_short", "This file is too short for that many parts.") : '';

  return <View style={{ flex: 1 }}>{playing ? <InAppVideo uri={playing.uri} title={playing.title} onClose={() => setPlaying(null)} /> : null}<Screen onRefresh={async () => setAgain(n => n + 1)}>
    <Header title={$t("app.screens.StudioTools.title", "Studio tools")} sub={$t("app.screens.StudioTools.sub", "Your original is never changed")} />
    {bad ? <Card><Text accessibilityRole="alert" style={T.body}>{bad.trim() || $t("app.screens.StudioTools.no_load", "Studio tools couldn't be loaded.")}</Text><Btn small kind="ghost" title={$t("app.screens.StudioTools.again", "Try again")} onPress={() => setAgain(n => n + 1)} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></Card>
      : !info ? <Text style={T.small}>{$t("app.screens.StudioTools.loading", "Loading")}</Text>
      : !info.ready || !can ? <Card><Text style={T.body}>{$t("app.screens.StudioTools.not_ready", "Studio tools aren't ready yet. Please come back later.")}</Text></Card>
      : <Card>
        <View style={[row, { marginTop: 0 }]}>{TOOL_IDS.filter(t => info.tools[t]).map(t => <Chip key={t} label={name(t)} active={t === tool} onPress={() => choose(t)} />)}</View>
        {ofPhotos(tool) && p ? <PhotosPart tool={tool} list={photos} onList={setPhotos} picks={p} set={set} formats={can.formats} busy={!!busy} run={run} onStart={start} name={name(tool)} /> : null}
        {tool === 'tts' ? <VoicePart onMade={() => { asked.current = 0; list().catch(() => {}); }} /> : null}
        {ofPhotos(tool) || tool === 'tts' ? null : <Btn kind="ghost" icon={needsVideo(tool) ? 'film' : 'music'} disabled={!!busy} onPress={pick} style={{ marginTop: S.md }}
          title={src ? $t("app.screens.StudioTools.another", "Choose another file") : needsVideo(tool) ? $t("app.screens.StudioTools.choose_video", "Choose a video") : $t("app.screens.StudioTools.choose_sound", "Choose a sound")} />}
        {src && p ? <View>
          <Text numberOfLines={1} style={[T.small, { marginTop: 8 }]}>{src.name}{src.dur ? ` · ${clock(src.dur)}` : ''}</Text>
          {tool === 'colour' ? <ColourPart src={src} picks={p} set={set} onError={m => show(m, 'err')} /> : null}
          {asksQuality(tool) ? <>
            <Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.StudioTools.quality", "Quality")}</Text>
            <View style={row}>{can.qualities?.map(q => <React.Fragment key={q.id}><Ev motionKey="glow.r132_studio_download_quality" kind="pop" when={q.id === p.quality} trigger={q.id === p.quality}><Chip label={q.id} active={q.id === p.quality} onPress={() => (q.why ? show(q.why, 'err') : set({ quality: q.id }))} /></Ev></React.Fragment>)}</View>
            <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.StudioTools.never_bigger", "A video is never made bigger than the one you chose.")}</Text>
            {tool === 'export' ? <><Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.StudioTools.frames", "Pictures a second")}</Text>
            <View style={row}>{[0, 24, 30, 60].map(n => <Chip key={n} label={n ? String(n) : $t("app.screens.StudioTools.as_it_is", "As it is")} active={n === p.fps} onPress={() => set({ fps: n })} />)}</View></> : null}</> : null}
          {isCut(tool) ? <Ev key={tool} motionKey={tool === 'cut_video' ? 'both.r132_screen_video_cutter_enter' : 'both.r132_screen_audio_cutter_enter'} kind="rise"><View style={row}>{(['keep', 'remove', 'split', 'silence'] as const).map(c => <React.Fragment key={c}><Ev motionKey="glow.r132_studio_cutter_split" kind="pop" when={c === 'split' && p.cut === c} trigger={p.cut === c}><Chip label={cutName(c)} active={p.cut === c} onPress={() => set({ cut: c, parts: c === 'split' ? Math.max(2, p.parts) : p.parts })} /></Ev></React.Fragment>)}</View></Ev> : null}
          {tool === 'photos' || (isCut(tool) && p.cut === 'split') ? <>
            <Text style={[T.h3, { marginTop: S.md }]}>{tool === 'photos' ? $t("app.screens.StudioTools.how_many_photos", "How many photos") : $t("app.screens.StudioTools.how_many_parts", "How many parts")}</Text>
            <View style={row}>{(tool === 'photos' ? [1, 2, 3, 5, 10] : [2, 3, 4, 5, 10]).map(n => <Chip key={n} label={String(n)} active={p.parts === n && !p.every} onPress={() => set({ parts: n, every: 0 })} />)}</View>
            {tool === 'cut_video' && can.every?.length ? <><Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.StudioTools.for_moods", "Or for Moods, parts of")}</Text><View style={row}>{can.every.map(n => <Chip key={n} label={$t("app.screens.StudioTools.secs", "{n} seconds").replace('{n}', String(n))} active={p.every === n} onPress={() => set({ every: n })} />)}</View></> : null}</> : null}
          {tool === 'photos' || tool === 'gif' || (isCut(tool) && (p.cut === 'keep' || p.cut === 'remove')) ? <>
            {src.dur > 1 ? <TrimBar key={src.url} duration={src.dur} start={p.start} end={p.end} maxLen={can.maxSec ?? src.dur} onChange={(s, e) => set({ start: s, end: e })} /> : null}
            <View style={{ flexDirection: 'row', gap: 8 }}><Time label={$t("app.screens.StudioTools.start_at", "Start")} value={p.start} onSet={n => set({ start: n })} /><Time label={$t("app.screens.StudioTools.end_at", "End")} value={p.end} onSet={n => set({ end: n })} /></View>
            {tool === 'photos' ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.StudioTools.photo_times", "One photo is taken at the start time. More photos are spread evenly up to the end time.")}</Text> : null}</> : null}
          <Text style={[T.h3, { marginTop: S.md }]}>{$t("app.screens.StudioTools.format", "Format")}</Text>
          <Ev key={`f-${tool}`} motionKey="both.r132_screen_download_format_enter" kind="rise"><View style={row}>{can.formats.map(f => <Chip key={f} label={f.toUpperCase()} active={f === p.format} onPress={() => set({ format: f })} />)}</View></Ev>
          {tool !== 'photos' && tool !== 'gif' && !isVideo(tool) && p.format !== 'wav' ? <View style={row}>{info.bitrates.map(b => <Chip key={b} label={`${b} kbps`} active={b === p.bitrate} onPress={() => set({ bitrate: b })} />)}</View> : null}
          {(isVideo(tool) || tool === 'gif') && info.watermark !== 'none' ? (info.withoutWatermark
            ? <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.md }}><Text style={T.body}>{$t("app.screens.StudioTools.no_watermark", "Without watermark")}</Text><Toggle value={p.plain} onChange={v => set({ plain: v })} label={$t("app.screens.StudioTools.no_watermark", "Without watermark")} /></View>
            : <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.StudioTools.watermark", "The video carries your name and LoopVib in a corner.")}</Text>) : null}
          {tool === 'export' && info.tools.convert_audio ? <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.md }}><Text style={T.body}>{$t("app.screens.StudioTools.also_sound", "Also save the sound")}</Text><Toggle value={p.sound} onChange={v => set({ sound: v })} label={$t("app.screens.StudioTools.also_sound", "Also save the sound")} /></View> : null}
          {ads ? <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.md }}><Text style={T.body}>{$t("app.screens.StudioTools.for_ads", "Offer it in my Ads Manager")}</Text><Ev motionKey="glow.r132_studio_ad_from_studio" kind="pop" when={p.ads} trigger={p.ads}><Toggle value={p.ads} onChange={v => set({ ads: v })} label={$t("app.screens.StudioTools.for_ads", "Offer it in my Ads Manager")} /></Ev></View> : null}
          {whyText ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 8, color: C.danger }]}>{whyText}</Text> : null}
          <Btn title={name(tool)} disabled={!!busy || !!why} onPress={start} style={{ marginTop: S.md }} /></View> : null}
        {busy ? <Ev motionKey="glow.r132_studio_convert_progress" kind="rise"><Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 8 }]}>{busy}</Text></Ev> : null}
      </Card>}
    {info?.ready && can && jobs && !jobs.length ? <EmptyArt k="both.r132_screen_converters_empty_art" icon="film" /> : null}
    {jobs ? <MoodsPart jobs={jobs} busy={!!busy} run={run} say={show} /> : null}
    {jobs?.length ? <Section title={$t("app.screens.StudioTools.your_files", "Your files")}>{jobs.slice(0, shown).map(j => <Card key={j.id} style={{ marginBottom: 8 }}>
      <Text style={T.h3}>{name(j.type)}{j.parts ? ` · ${j.part}/${j.parts}` : ''}</Text>
      <Text style={T.small}>{says(j)}{j.size ? ` · ${(j.size / 1_048_576).toFixed(1)} MB` : ''}</Text>
      {j.status === 'done' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
        {isVideo(j.type as ToolId) ? <Btn small kind="ghost" icon="play" title={$t("app.screens.StudioTools.play", "Play")} disabled={!!busy} onPress={() => play(j)} /> : null}
        <Btn small kind="ghost" icon="download" title={$t("app.screens.StudioTools.save_phone", "Save to my phone")} disabled={!!busy} onPress={() => save(j)} /></View> : null}</Card>)}
      {jobs.length > shown ? <Btn small kind="ghost" title={$t("app.screens.StudioTools.more", "Show more")} onPress={() => setShown(n => n + 20)} style={{ alignSelf: 'flex-start' }} /> : null}</Section> : null}
  </Screen>{toast}</View>;
}
