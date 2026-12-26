// L1151 Language Pulse (features.languagePulse, OFF): a "Languages" chip row on Explore (Drift). Picking a language opens a
// list of public posts written in it, newest first (GET /discover/by-language, "More" pages on). Nothing at all while OFF.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { t as $t, useSwitch } from '../lib/config';
import React, { useState } from 'react';
import { View, Text, Pressable, ScrollView } from 'react-native';
import { call, online } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { Chip } from './UI';
import { pulseLangs, pulsePath, mergePulse } from '../lib/languagePulse';

type Item = { id: string; by?: string; text?: string; authors?: Record<string, { name?: string }> };

export function LanguagePulse({ navigation }: { navigation: any }) {
  const on = useSwitch('languagePulse');
  const [lang, setLang] = useState<string | null>(null);
  const [st, setSt] = useState<{ items: Item[]; next: string | null; loading: boolean; err?: string; langs?: string[] }>({ items: [], next: null, loading: false });
  const load = (code: string, before: string | null) => {
    if (!online()) { setSt(x => ({ ...x, err: $t("app.components.LanguagePulse.offline", "You're offline") })); return; }
    setSt(x => ({ ...x, loading: true, err: undefined }));
    call<any>('GET', pulsePath(code, before))
      .then(r => setSt(x => ({ items: before ? mergePulse(x.items, r.items ?? []) : (r.items ?? []), next: r.next ?? null, loading: false, langs: r.langs ?? x.langs })))
      .catch(e => setSt(x => ({ ...x, loading: false, err: e?.message ?? $t("app.components.LanguagePulse.failed", "Could not load") })));
  };
  if (!on) return null;
  const pick = (code: string) => { if (code === lang) { setLang(null); return; } setLang(code); setSt(x => ({ items: [], next: null, loading: false, langs: x.langs })); load(code, null); };
  return (
    <View style={{ marginBottom: S.md }}>
      <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.components.LanguagePulse.title", "LANGUAGES")}</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
        {pulseLangs(st.langs).map(l => <Chip key={l.code} label={l.name} active={lang === l.code} onPress={() => pick(l.code)} />)}
      </ScrollView>
      {lang ? (
        <View style={{ marginTop: S.sm, borderRadius: 12, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface }}>
          {st.items.map(p => (
            <Pressable key={p.id} accessibilityRole="button" onPress={() => navigation.navigate('Comments', { id: p.id })} style={{ padding: vsp(12), borderBottomWidth: 1, borderBottomColor: C.line }}>
              {p.by && p.authors?.[p.by]?.name ? <Text style={[T.tiny, { marginBottom: 2 }]}>{p.authors[p.by].name}</Text> : null}
              <Text style={T.small} numberOfLines={3}>{p.text ?? ''}</Text>
            </Pressable>))}
          {!st.loading && !st.err && !st.items.length ? <Text style={[T.small, { padding: vsp(12) }]}>{$t("app.components.LanguagePulse.empty", "No posts in this language yet.")}</Text> : null}
          {st.err ? <Text style={[T.small, { padding: vsp(12), color: C.inkSoft }]}>{st.err}</Text> : null}
          {st.loading ? <Text style={[T.small, { padding: vsp(12) }]}>{$t("app.components.LanguagePulse.loading", "Loading…")}</Text> : null}
          {st.next && !st.loading ? <Pressable accessibilityRole="button" onPress={() => load(lang, st.next)} style={{ padding: vsp(12), alignItems: 'center' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t("app.components.LanguagePulse.more", "More")}</Text></Pressable> : null}
        </View>) : null}
    </View>
  );
}
