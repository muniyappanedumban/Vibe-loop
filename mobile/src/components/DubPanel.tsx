// R49/R125 dubbing of a posted video (server: backend/app/dubbing.py). Shown on the video's own timeline only while features.autoDub === true.
// Our own speech-to-text, translation and voices; the result is a separate sound track the author listens to and checks, every sentence shown
// in both languages and marked as made by a machine. Nothing on the post changes here.
import { sayWith } from '../lib/sayWith';
import { Ev } from '../lib/motionEvent';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { Btn, Chip } from './UI';
import { AudioPlayer } from './AudioPlayer';
import { ShareVoice } from '../ideas/Hooks';
import { T, S } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, LANG_NAMES } from '../lib/config';

type Line = { at: number; until: number; said: string; dubbed: string };
type Job = { status: string; lang?: string; url?: string | null; lines?: Line[]; error?: string | null };
const busy = (s?: string) => s === 'queued' || s === 'running';

export function DubPanel({ path }: { path: string }) {
  const [langs, setLangs] = useState<string[] | null>(null); const [why, setWhy] = useState<string | null>(null);
  const [job, setJob] = useState<Job | null>(null); const [msg, setMsg] = useState(''); const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => { call<Job>('GET', `${path}/dub`).then(j => { if (alive.current) setJob(j); }, () => {}); }, [path]);
  const open = () => call<{ languages: string[]; why: string | null }>('GET', '/dub/languages')
    .then(r => { if (alive.current) { setLangs(r.languages); setWhy(r.why); } }, (e: any) => alive.current && setMsg(e.message ?? ''));
  const wait = async () => {   // up to about 15 minutes; leaving the screen stops asking, the job goes on
    for (let i = 0; i < 180 && alive.current; i++) {
      await new Promise(r => setTimeout(r, 5000)); if (!alive.current) return;
      const j = await call<Job>('GET', `${path}/dub`).catch(() => null); if (!j || !alive.current) continue;
      setJob(j); if (!busy(j.status)) return;
    }
  };
  const start = async (lang: string) => {
    setMsg(''); try { const r = await call<Job>('POST', `${path}/dub`, { lang }); setJob({ status: r.status, lang }); wait(); }
    catch (e: any) { setMsg(e.message ?? $t("app.components.DubPanel.did_not_work", "That didn't work. Try again.")); }
  };
  const name = (c?: string) => (c && LANG_NAMES[c]) || c || '';
  return <View style={{ gap: S.sm }}>
    {!langs && !busy(job?.status) ? <Btn small kind="ghost" title={$t("app.components.DubPanel.dub", "Dub into another language")} onPress={open} /> : null}
    {langs ? (langs.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{langs.map(c => <Ev key={c} motionKey="glow.r132_studio_language_pick" kind="pop" when={job?.lang === c} trigger={job?.lang === c}><Chip label={name(c)} active={job?.lang === c} onPress={() => { if (!busy(job?.status)) start(c); }} /></Ev>)}</View>
      : <Text style={T.small}>{why || $t("app.components.DubPanel.none_here", "Dubbing isn't available on this server yet.")}</Text>) : null}
    {busy(job?.status) ? <Text style={T.small} accessibilityLiveRegion="polite">{$t("app.components.DubPanel.making", "Making the dubbed sound. You can leave this screen.")} ({name(job?.lang)})</Text> : null}
    {job?.status === 'done' && job.url ? <View style={{ gap: S.xs }}>
      <AudioPlayer url={job.url} title={sayWith($t('app.components.DubPanel.dubbed_in', "Dubbed in {x}"), name(job.lang))} sub={$t("app.components.DubPanel.by_machine", "Made by a machine. Check every line before you use it.")} />
      <ShareVoice path={path} lang={job.lang!} />{/* ideas26 #5 (dubTracks, OFF) */}
      {(job.lines ?? []).slice(0, 60).map((l, i) => <Text key={i} style={T.small} selectable>{`${Math.floor(l.at / 60)}:${String(Math.floor(l.at % 60)).padStart(2, '0')}  ${l.said}  →  ${l.dubbed}`}</Text>)}
    </View> : null}
    {job && !busy(job.status) && job.status !== 'none' && job.error ? <Text style={T.small}>{job.error}</Text> : null}
    {msg ? <Text style={T.small}>{msg}</Text> : null}
  </View>;
}
