// Keepers — quick saved Drops (classic). Save Stack has collections. Admin-switchable.
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, ScrollView, StyleSheet, FlatList, useWindowDimensions, TextInput } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, DemoTag, Thumb, Avatar, LoadState, Section, Field, Row, IconBtn, useToast, hsl } from '../components/UI';
import { Icon } from '../components/Icon';
import { VibeMoji } from '../components/VibeMoji';
import { REACTIONS } from '../lib/vibemoji';
import { useSocial, creator, compact, Post } from '../store/useSocial';
import { useStore } from '../store/useStore';
import { ago } from '../lib/util';
import { useFeature, useT } from '../lib/config';
import { Media } from '../components/Lens';
import { VideoClip } from '../components/VideoClip';
import { ReactionSheet } from '../components/ReactionSheet';
import { mediaUri } from '../lib/mediaUri';
import { Linking } from 'react-native';
import { chat } from '../chat/useChat';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { DropGrid } from '../components/DropGrid';
import { switchModule } from '../components/ModuleSwitch';

export function Vault({ navigation, topSlot }: any) {
  const st = useSocial(); const [srv, setSrv] = useState<Post[] | null>(null); const [gone, setGone] = useState<string[]>([]); const [err, setErr] = useState('');
  // The server's list: the Drops on this phone are only the ones its feed has loaded. Offline or with the library off, those are shown.
  const [wait, setWait] = useState(online);      // the first answer is on its way: not "nothing saved" yet
  const load = () => { const mine = scope(); setErr(''); return call<{ items: Post[] }>('GET', '/me/library/saved').then(r => { if (same(mine)) { setSrv(r.items); setGone([]); setErr(''); } }).catch(e => { if (same(mine) && e?.status !== 403) setErr(e?.message ?? $t("app.components.DropGrid.failed", "That didn't load. Try again.")); }).finally(() => setWait(false)); };
  useEffect(() => { if (online()) load(); }, []);
  // Says what is wanted (not "the other way round"), and the Drop goes only when the server has said yes.
  const remove = (p: Post) => { if (!srv) return st.save(p.id); const mine = scope();
    call('POST', `/edges/save/${encodeURIComponent(p.id)}`, { on: false }).then(() => { if (same(mine)) { setErr(''); setGone(x => [...x, p.id]); useSocial.setState(s => ({ saved: s.saved.filter(x => x !== p.id) })); } }).catch(e => { if (same(mine)) setErr(e?.message ?? $t("app.components.DropGrid.not_removed", "Not removed. Try again.")); }); };
  const saved = srv ? srv.filter(p => !gone.includes(p.id)) : st.posts.filter(p => st.saved.includes(p.id));
  return (
    <Screen onRefresh={online() ? load : undefined}>
      <Header title={$t("app.screens.Keepers.keepers", "Keepers")} sub={srv || !online() ? `${saved.length} saved` : undefined} />
      {topSlot}
      <DropGrid posts={saved} navigation={navigation} onRemove={remove} />
      {err && !srv ? <LoadState err={err} onRetry={load} /> : err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 12 }]}>{err}</Text> : null}
      {!saved.length && !err && (srv || !online() || !wait) ? <Text style={T.small}>{$t("app.screens.Keepers.tap_the_bookmark_on_any_post_to_save_it_", "Tap the bookmark on any post to save it here.")}</Text> : null}
    </Screen>
  );
}
