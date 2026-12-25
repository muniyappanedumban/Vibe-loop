// What a person may tell us for ads (contract v1 §5; features.adsGender, adsReadLang, OFF): asked once, optional, never shown to anybody, changed or
// taken back in Ad preferences. The server says whether to ask (GET /me/ads-about `ask`); "Rather not say" is an answer too. Adults only. Never in Hush.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip } from './UI';
import { MoModal } from '../lib/motion';
import { call, online, useSession } from '../lib/api';
import { LANG_NAMES, t as $t, useConfig, useSwitch } from '../lib/config';
import { DOCS, useConsents } from '../lib/consents';
import { mayAskPlace } from '../lib/locationConsent';
import { AD_LANGS } from '../lib/shopAd';
import { saver } from '../lib/saver';
import { useRoute } from '../lib/guard';

const K = 'app.components.AdsAbout.';
export type Gender = 'woman' | 'man' | 'other' | 'unsaid';
export type AdsAboutMe = { ask: boolean; gender: Gender | null; readLangs: string[] };
const GENDERS = (): [Gender, string][] => [['woman', $t(K + 'woman', 'Woman')], ['man', $t(K + 'man', 'Man')], ['other', $t(K + 'other', 'Another')], ['unsaid', $t(K + 'unsaid', 'Rather not say')]];
const put = (b: Partial<Pick<AdsAboutMe, 'gender' | 'readLangs'>>) => call<AdsAboutMe>('PUT', '/me/ads-about', b);

/** Ad preferences: see it, change it, take it back. */
export function AdsAboutCard({ fail }: { fail: (m: string) => void }) {
  const gender = useSwitch('adsGender'), langs = useSwitch('adsReadLang'), uid = useSession(s => s.activeId); const [m, setM] = useState<AdsAboutMe | null>(null); const no = useRef(fail); no.current = fail;
  const get = () => call<AdsAboutMe>('GET', '/me/ads-about'); const keep = useRef(saver<AdsAboutMe>({ set: setM, load: get, fail: (e: any) => no.current(e.message) })).current;
  useEffect(() => { setM(null); if ((!gender && !langs) || !online()) return; let live = true; get().then(x => { if (live) setM(x); }, () => {}); return () => { live = false; }; }, [gender, langs, uid]);
  if (!m) return null; const read = m.readLangs ?? []; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;
  return <Card style={{ marginTop: S.md }}>
    {gender ? <><Text style={T.h3}>{$t(K + 'q', 'Woman or man?')}</Text><Text style={T.small}>{$t(K + 'sub', 'Optional. It helps ads fit you. Nobody sees it, and it is not on your profile.')}</Text>
      <View style={wrap}>{GENDERS().map(([k, l]) => <Chip key={k} label={l} active={m.gender === k} onPress={() => keep(() => put({ gender: k }).then(get))} />)}</View></> : null}
    {langs ? <><Text style={[T.h3, gender && { marginTop: S.lg }]}>{$t(K + 'read', 'Languages I read')}</Text><Text style={T.small}>{$t(K + 'read_sub', 'Optional. Ads can come in these languages.')}</Text>
      <View style={wrap}>{AD_LANGS.map(k => [k, (LANG_NAMES as Record<string, string>)[k] ?? k]).map(([k, l]) => <Chip key={k} label={l} active={read.includes(k)} onPress={() => keep(() => put({ readLangs: read.includes(k) ? read.filter(x => x !== k) : [...read, k] }).then(get))} />)}</View></> : null}
  </Card>;
}

/** The question, once. Not over the terms, not in Hush, not on a day another question was asked. Closing it counts as "rather not say". */
export function AdsAboutHost() {
  const on = useSwitch('adsGender'), uid = useSession(s => s.activeId), side = useRoute(x => x.module), papers = useRoute(x => x.overlay === 'consent'), ready = useConsents(x => mayAskPlace(x.c, d => DOCS[d as keyof typeof DOCS]?.required === true));
  const [ask, setAsk] = useState<string | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null); const asked = useRef<string | null>(null);
  useEffect(() => { setAsk(a => (a === uid ? a : null)); if (!on || !uid || !ready || side !== 'social' || asked.current === uid || !online()) return; let live = true;
    const t = setTimeout(async () => { const P = require('../lib/push') as typeof import('../lib/push'); if (await P.askedToday()) return; const r = await call<AdsAboutMe>('GET', '/me/ads-about').catch(() => null);
      if (!live || !r?.ask || useSession.getState().activeId !== uid || (await P.askedToday()) || !live) return; asked.current = uid; await P.markAsked(); if (live) setAsk(uid); }, 6000);      // after the place question, which comes first
    return () => { live = false; clearTimeout(t); }; }, [on, uid, ready, side]);
  const say = async (gender: Gender) => { const who = ask; if (!who || busy || useSession.getState().activeId !== who) return; setBusy(true); setErr(null); try { await put({ gender }); setAsk(a => (a === who ? null : a)); } catch (e: any) { setErr(e?.message || $t(K + 'not_saved', 'Not saved. Try again.')); } finally { setBusy(false); } };
  if (!ask || papers || side !== 'social') return null;
  return <MoModal low transparent animationType="fade" visible onRequestClose={() => say('unsaid')}><View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.45)', justifyContent: 'flex-end' }}>
    <View accessibilityViewIsModal style={{ backgroundColor: C.surface, padding: S.lg, borderTopLeftRadius: 20, borderTopRightRadius: 20 }}>
      <Text style={T.h3} accessibilityRole="header">{$t(K + 'q', 'Woman or man?')}</Text><Text style={[T.body, { marginVertical: S.sm }]}>{$t(K + 'once', 'Optional, and we ask only once. It helps ads fit you. Nobody sees it. You can change it in Ad preferences.')}</Text>
      {err ? <Text accessibilityLiveRegion="assertive" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{err}</Text> : null}
      {GENDERS().map(([k, l]) => <Btn key={k} kind="ghost" title={l} disabled={busy} onPress={() => say(k)} style={{ marginTop: S.sm }} />)}
    </View></View></MoModal>;
}
