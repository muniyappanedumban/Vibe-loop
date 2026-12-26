// L992 Namma Voice (features.nammaVoice + features.audioPosts, OFF): "your language, your voice" on Explore (Drift).
// Pick a language: public audio Drops tagged with it (GET /namma-voice), played with the audio Drop player. Record a short voice
// (the voice-note recorder, up to limits.nammaVoiceMaxSec), post it as an audio Drop (POST /posts kind "audio") and tag it (POST /namma-voice/tag).
// Nothing at all while OFF.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { t as $t, useConfig, useLimit } from '../lib/config';
import React, { useState } from 'react';
import { View, Text, Pressable, ScrollView } from 'react-native';
import { call, online } from '../lib/api';
import { uploadMedia } from '../lib/uploads';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { C, S, T } from '../theme/tokens';
import { Chip } from './UI';
import { AudioPost } from './AudioPost';
import { nammaLangs, nammaPath, mergeNamma, nammaOn, nammaFits } from '../lib/nammaVoice';

type Item = { id: string; text?: string; mediaUrl?: string; durationSec?: number };

export function NammaVoice() {
  const on = useConfig(c => nammaOn(c.cfg.features as any));
  const maxSec = useLimit('nammaVoiceMaxSec', 60);
  const [lang, setLang] = useState<string | null>(null);
  const [st, setSt] = useState<{ items: Item[]; next: string | null; loading: boolean; err?: string; langs?: string[] }>({ items: [], next: null, loading: false });
  const [busy, setBusy] = useState(false);
  const load = (code: string, before: string | null) => {
    if (!online()) { setSt(x => ({ ...x, err: $t("app.components.NammaVoice.offline", "You're offline") })); return; }
    setSt(x => ({ ...x, loading: true, err: undefined }));
    call<any>('GET', nammaPath(code, before))
      .then(r => setSt(x => ({ items: before ? mergeNamma(x.items, r.items ?? []) : (r.items ?? []), next: r.next ?? null, loading: false, langs: r.langs ?? x.langs })))
      .catch(e => setSt(x => ({ ...x, loading: false, err: e?.message ?? $t("app.components.NammaVoice.failed", "Could not load") })));
  };
  const post = async (f: { uri: string; durationSec: number }) => {
    if (!lang) return;
    if (!nammaFits(f.durationSec, maxSec)) { setSt(x => ({ ...x, err: $t("app.components.NammaVoice.too_long", "At most {n} seconds").replace('{n}', String(maxSec)) })); return; }
    setBusy(true);
    try {
      const up = await uploadMedia(f.uri, 'audio/m4a', `namma-voice-${Date.now()}.m4a`);
      const p = await call<any>('POST', '/posts', { kind: 'audio', text: '', mediaUrl: up.url, audience: 'public' });
      await call('POST', '/namma-voice/tag', { postId: p.id, lang });
      load(lang, null);
    } catch (e: any) { setSt(x => ({ ...x, err: e?.message ?? $t("app.components.NammaVoice.failed", "Could not load") })); }
    finally { setBusy(false); }
  };
  const rec = useVoiceRecorder(f => { post(f); }, m => setSt(x => ({ ...x, err: m })), maxSec);
  if (!on) return null;
  const pick = (code: string) => { if (code === lang) { setLang(null); return; } setLang(code); setSt(x => ({ items: [], next: null, loading: false, langs: x.langs })); load(code, null); };
  return (
    <View style={{ marginBottom: S.md }}>
      <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.components.NammaVoice.title", "NAMMA VOICE")}</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
        {nammaLangs(st.langs).map(l => <Chip key={l.code} label={l.name} active={lang === l.code} onPress={() => pick(l.code)} />)}
      </ScrollView>
      {lang ? (
        <View style={{ marginTop: S.sm, borderRadius: 12, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, paddingBottom: vsp(8) }}>
          <Pressable hitSlop={{ top: 5, bottom: 5, left: 12, right: 12 }} accessibilityRole="button" disabled={busy} onPress={() => (rec.on ? rec.stop(true) : rec.start())} style={{ margin: 12, paddingVertical: vsp(8), paddingHorizontal: vsp(14), borderRadius: 18, alignSelf: 'flex-start', backgroundColor: rec.on ? C.pinkSoft : C.violetSoft }}>
            <Text style={{ color: rec.on ? C.pink : C.violet, fontWeight: '700' }}>{busy ? $t("app.components.NammaVoice.posting", "Posting…") : rec.on ? $t("app.components.NammaVoice.stop", "Stop and post") : $t("app.components.NammaVoice.record", "Record your voice (up to {n}s)").replace('{n}', String(maxSec))}</Text>
          </Pressable>
          {st.items.map(p => p.mediaUrl ? <AudioPost key={p.id} url={p.mediaUrl} text={p.text} durationSec={p.durationSec} /> : null)}
          {!st.loading && !st.err && !st.items.length ? <Text style={[T.small, { padding: vsp(12) }]}>{$t("app.components.NammaVoice.empty", "No voices in this language yet. Be the first.")}</Text> : null}
          {st.err ? <Text style={[T.small, { padding: vsp(12), color: C.inkSoft }]}>{st.err}</Text> : null}
          {st.loading ? <Text style={[T.small, { padding: vsp(12) }]}>{$t("app.components.NammaVoice.loading", "Loading…")}</Text> : null}
          {st.next && !st.loading ? <Pressable accessibilityRole="button" onPress={() => load(lang, st.next)} style={{ padding: vsp(12), alignItems: 'center' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t("app.components.NammaVoice.more", "More")}</Text></Pressable> : null}
        </View>) : null}
    </View>
  );
}
