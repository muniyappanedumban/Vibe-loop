// Adaptive streaming (EM-18-020 / EM-13-054). When the server has HLS renditions of a public video (features.hlsRenditions),
// play the master playlist so the player picks a rung by bandwidth — or a fixed rung the viewer chose. The choice is
// remembered on the device. Without renditions (older server, switch off, still building) the original MP4 plays.
import { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, useSession } from './api';
import { useConfig } from './config';
import { useSound } from './soundPrefs';
import { qualityFor } from './clearSound';
import { dietSize } from '../handy/live/speed';

export type Quality = 'auto' | string;   // 'auto' or '240p' | '360p' | …
const KEY = 'vl.videoQuality';
let current: Quality = 'auto'; const subs = new Set<(q: Quality) => void>();
AsyncStorage.getItem(KEY).then(v => { if (v) { current = v; subs.forEach(f => f(v)); } }).catch(() => {});
export function useQuality(): [Quality, (q: Quality) => void] {
  const [q, setQ] = useState(current);
  useEffect(() => { subs.add(setQ); setQ(current); return () => { subs.delete(setQ); }; }, []);
  return [q, (v: Quality) => { current = v; AsyncStorage.setItem(KEY, v).catch(() => {}); subs.forEach(f => f(v)); }];
}

type Info = { master: string; playlists: Record<string, string>; renditions: string[] };
const cache = new Map<string, Info | null>();
const mediaId = (uri: string) => (/\/media\/([0-9a-f]{8,40})\.(mp4|mov|webm|m4v)/.exec(uri) || [])[1];

/** The URL to play for `uri`, plus the renditions on offer (empty = original file only). */
export function useStream(uri: string, choose?: (picked: Quality, all: string[]) => Quality): { src: string; renditions: string[] } {
  const on = useConfig(s => (s.cfg.features as any)?.hlsRenditions === true);
  const [own] = useQuality(); const [sc, sp] = useSound(); const id = mediaId(uri);
  const [info, setInfo] = useState<Info | null>(id ? cache.get(id) ?? null : null);
  useEffect(() => {
    if (!on || !id || cache.has(id)) return;
    call<any>('GET', `/media/hls/${id}`).then(r => { const v = r.status === 'done' && r.master ? r as Info : null; cache.set(id, v); setInfo(v); }).catch(() => cache.set(id, null));
  }, [on, id]);
  if (!on || !info) return { src: uri, renditions: [] };
  const base = useSession.getState().apiUrl;
  const set = own === 'auto' && sc?.picture ? qualityFor(sp.picture, info.renditions) : own;   // a size picked on the video itself wins over the Sound and picture page
  const q = set === 'auto' ? dietSize(info.renditions) ?? set : set;      // "Data diet" (OFF): the data that is left, on mobile data
  const want = choose ? choose(q, info.renditions) : q;      // the player everywhere: inside the admin's highest
  const pick = want !== 'auto' && info.playlists[want] ? info.playlists[want] : info.master;
  return { src: base + pick, renditions: info.renditions };
}
