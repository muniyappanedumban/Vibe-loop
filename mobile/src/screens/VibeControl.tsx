// R168/R171 VibeControl (features.vibeControl, OFF): one home for the person's own settings in the owner's 24 sections, light and dark through the
// theme tokens. It only READS (GET /me/vibecontrol); each row opens the one screen that already changes it, so there is no second settings store.
// A setting LoopVib holds shows why (off, set by LoopVib, update the app, not available) and can't be opened to change.
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row, Btn, Segmented, ToggleRow, Field } from '../components/UI';
import { grouped, CATEGORIES, CATEGORY_ICON } from '../lib/settingsGroups';
import { View, Pressable, TextInput, StyleSheet } from 'react-native';
import { Icon } from '../components/Icon';
import { useSkyline } from '../theme/skylineHooks';

import type { Section } from '../lib/settingsGroups';

/** The route that changes a setting → the app screen that already holds it (only these; anything else is shown, not opened). */
export const OPENS: Record<string, [string, any?]> = {
  '/me/hush-settings': ['HushSettings'], '/me/profile': ['EditProfile'], '/social-prefs': ['Trust'], '/me/seo': ['Trust'], '/me/handle': ['ChangeHandle'],
  '/me/export': ['MyData'], '/me/region': ['EditProfile'], '/me/ad-preferences': ['AdPreferences'], '/me/account-mode': ['Accounts'],
};
const WHY = (w: string): string => ({
  "off": $t('app.screens.VibeControl.why.off', "Turned off by LoopVib"),
  "not available": $t('app.screens.VibeControl.why.not_available', "Not available on your account"),
  "not yet": $t('app.screens.VibeControl.why.not_yet', "Not started yet"),
  "ended": $t('app.screens.VibeControl.why.ended', "No longer offered"),
  "update the app": $t('app.screens.VibeControl.why.update', "Update the app to change this"),
  "set by LoopVib": $t('app.screens.VibeControl.why.set', "Set by LoopVib")
} as Record<string, string>)[w] ?? w;

/** R171: Hush and Glow apart where it applies; the other sections are the person's whole account and show on both. */
export const SIDE: Record<string, 'hush' | 'glow'> = { hush: 'hush', talk: 'hush', circle: 'hush', glow: 'glow', pulse: 'glow', flow: 'glow', flicks: 'glow', blinks: 'glow',
  creator: 'glow', market: 'glow', reach: 'glow' };
type Side = 'all' | 'hush' | 'glow';
export const onSide = (id: string, side: Side) => side === 'all' || !SIDE[id] || SIDE[id] === side;

/** vibeloop5's "Others may save my media" default (features.mediaDownloads): nothing at all while it is off. */
function SaveMediaDefault() {
  const on = useConfig(c => (c.cfg.features as any)?.mediaDownloads === true); const [allow, setAllow] = useState<boolean | null>(null);
  useEffect(() => { if (on && online()) call<{ allow: boolean }>('GET', '/me/downloads-default').then(r => setAllow(!!r.allow)).catch(() => {}); }, [on]);
  if (!on || allow === null) return null;
  const set = (v: boolean) => { const was = allow; setAllow(v); call('PUT', '/me/downloads-default', { allow: v }).catch(() => setAllow(was)); };
  return <Card><ToggleRow label={$t('app.screens.VibeControl.save_media', 'Others may save my media')} value={allow} onChange={set} /></Card>;
}

/** vibeloop5's "Hide filters I don't use" (features.filterCatalog): the person's own list, nothing while it is off. */
function HiddenFilters() {
  const on = useConfig(c => (c.cfg.features as any)?.filterCatalog === true);
  const [items, setItems] = useState<{ id: string; name: string }[] | null>(null); const [hidden, setHidden] = useState<string[]>([]); const last = React.useRef<string[]>([]); last.current = hidden;      // a hook: before the early return
  useEffect(() => { if (on && online()) call<any>('GET', '/filters?kind=photo').then(r => { setItems(r.items ?? []); setHidden(r.hidden ?? []); }).catch(() => {}); }, [on]);
  if (!on || !items?.length) return null;
  const flip = (id: string, show: boolean) => {      // from the newest list, so two quick taps both count; the newest answer wins
    const was = last.current; const next = show ? was.filter(x => x !== id) : [...new Set([...was, id])]; last.current = next; setHidden(next);
    call<{ ids: string[] }>('PUT', '/me/filters/hidden', { ids: next }).then(r => { if (last.current === next) setHidden(r.ids); }).catch(() => { if (last.current === next) { last.current = was; setHidden(was); } }); };
  return <Card><Text style={[T.small, { marginBottom: 4 }]}>{$t('app.screens.VibeControl.filters', "Photo filters · hide the ones you don't use")}</Text>
    {items.map(f => <ToggleRow key={f.id} label={f.name} value={!hidden.includes(f.id)} onChange={v => flip(f.id, v)} />)}</Card>;
}

/** The parts by what they are, not by their old coined names. */
const PART = (x: { id: string; name: string }): string => ({
  "hush": $t('app.screens.VibeControl.part.hush', "Hush"),
  "talk": $t('app.screens.VibeControl.part.talk', "Messages and calls"),
  "circle": $t('app.screens.VibeControl.part.circle', "Circle"),
  "glow": $t('app.screens.VibeControl.part.glow', "Glow"),
  "pulse": $t('app.screens.VibeControl.part.pulse', "Likes and comments"),
  "flicks": $t('app.screens.VibeControl.part.flicks', "Videos"),
  "lingo": $t('app.screens.VibeControl.part.lingo', "Language"),
  "sound": $t('app.screens.VibeControl.part.sound', "Sound"),
  "map": $t('app.screens.VibeControl.part.map', "Location"),
  "taste": $t('app.screens.VibeControl.part.taste', "What you see"),
  "reach": $t('app.screens.VibeControl.part.reach', "Ads"),
  "notify": $t('app.screens.VibeControl.part.notify', "Notifications"),
  "vault": $t('app.screens.VibeControl.part.vault', "Your data"),
  "assist": $t('app.screens.VibeControl.part.assist', "Help"),
  "control": $t('app.screens.VibeControl.part.control', "This phone"),
  "id": $t('app.screens.VibeControl.part.id', "Your ID"),
  "shield": $t('app.screens.VibeControl.part.shield', "Privacy and security"),
  "connect": $t('app.screens.VibeControl.part.connect', "Connections"),
} as Record<string, string>)[x.id] ?? x.name;
const VALUE = (v: string): string => ({
  "everyone": $t('app.screens.VibeControl.value.everyone', "Everyone"),
  "friends": $t('app.screens.VibeControl.value.friends', "Friends"),
  "nobody": $t('app.screens.VibeControl.value.nobody', "Nobody"),
  "auto": $t('app.screens.VibeControl.value.auto', "Automatic"),
  "always": $t('app.screens.VibeControl.value.always', "Always"),
  "never": $t('app.screens.VibeControl.value.never', "Never"),
  "wifi": $t('app.screens.VibeControl.value.wifi', "Only on Wi-Fi"),
  "en": $t('app.screens.VibeControl.value.en', "English"),
} as Record<string, string>)[v] ?? (/^[a-z]/.test(v) ? v[0].toUpperCase() + v.slice(1) : v);
export function shown(v: any): string {
  if (v === true) return $t('app.screens.VibeControl.on', 'On'); if (v === false) return $t('app.screens.VibeControl.off', 'Off');
  if (Array.isArray(v)) return v.length ? `${v.length}` : $t('app.screens.VibeControl.value.none', 'None'); if (v == null || typeof v === 'object') return ''; return VALUE(String(v));
}

export function VibeControl({ navigation }: any) {
  const [secs, setSecs] = useState<Section[] | null>(null); const [err, setErr] = useState(''); const [side, setSide] = useState<Side>('all');
  const load = () => { setErr(''); if (!online()) { setErr($t('app.screens.VibeControl.offline', "You're offline.")); return; }
    call<{ sections: Section[] }>('GET', '/me/vibecontrol').then(r => setSecs(r.sections)).catch(e => setErr(e?.status === 404 ? $t('app.screens.VibeControl.unavailable', "This isn't available right now.") : $t('app.screens.VibeControl.failed', "Couldn't load your settings."))); };
  useEffect(load, []);
  const [q, setQ] = useState(''); const [open, setOpen] = useState<string | null>(null);
  const groups = grouped((secs ?? []).filter(x => onSide(x.id, side)), q);
  const sky = useSkyline('glow');
  if (sky && secs) return <SkySettings sky={sky} groups={groups} q={q} setQ={setQ} open={open} setOpen={setOpen} navigation={navigation} onRefresh={load} />;
  return (
    <Screen onRefresh={load}>
      <Header title={$t('app.screens.VibeControl.title', 'VibeControl')} sub={$t('app.screens.VibeControl.sub', 'Every setting of yours, in one place')} />
      {err ? <Card><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t('app.screens.VibeControl.again', 'Try again')} onPress={load} /></Card> : null}
      {!secs && !err ? <Text style={T.small}>{$t('app.screens.VibeControl.loading', 'Loading…')}</Text> : null}
      <Segmented options={[{ key: 'all', label: $t('app.screens.VibeControl.all', 'All') }, { key: 'hush', label: 'Hush' }, { key: 'glow', label: 'Glow' }]} value={side} onChange={setSide} />
      <Field label={$t('app.screens.VibeControl.search', 'Search settings')} value={q} onChangeText={setQ} autoCorrect={false} />
      {secs && !groups.length ? <Text style={T.small}>{$t('app.screens.VibeControl.no_match', 'No setting matches.')}</Text> : null}
      {groups.map((g, gi) => {
        const label = CATEGORIES[g.n - 1][1]; const isOpen = !!q.trim() || open === g.key;
        return (
          <Card key={g.key}>
            <Row title={`${gi + 1}. ${$t('app.screens.VibeControl.cat.' + g.key, label)}`} sub={isOpen ? undefined : g.sections.map(PART).join(' · ')} onPress={() => setOpen(isOpen && !q.trim() ? null : g.key)} />
            {isOpen ? g.sections.map(s => (
              <React.Fragment key={s.id}>
                <Text style={[T.small, { marginTop: 6, marginBottom: 2 }]}>{PART(s)}</Text>
                {s.settings.map(x => {
                  const to = x.may ? OPENS[x.change] : undefined; const v = shown(x.value);
                  return <Row key={x.id} title={x.name} sub={x.may ? v : `${v ? v + ' · ' : ''}${WHY(x.why ?? '')}`} onPress={to ? () => navigation.navigate(to[0], to[1]) : undefined} />;
                })}
              </React.Fragment>
            )) : null}
          </Card>
        );
      })}
      {side !== 'hush' ? <><SaveMediaDefault /><HiddenFilters /></> : null}
    </Screen>
  );
}

/** R190 Skyline, settings choice 1 (owner pick): a numbered list, a tinted icon tile per category, search on top. Same rows and same
 *  rules as above (grouped(), hidden unavailable rows, held rows with their reason); only the look changes. */
function SkySettings({ sky, groups, q, setQ, open, setOpen, navigation, onRefresh }: { sky: NonNullable<ReturnType<typeof useSkyline>>; groups: ReturnType<typeof grouped>; q: string; setQ: (v: string) => void; open: string | null; setOpen: (v: string | null) => void; navigation: any; onRefresh: () => void }) {
  const { c, type, radius, space } = sky;
  return (
    <Screen onRefresh={onRefresh} background={sky.glass ? undefined : <View style={[StyleSheet.absoluteFill, { backgroundColor: c.bg }]} />}>
      <Header title={$t('app.screens.VibeControl.title', 'VibeControl')} sub={$t('app.screens.VibeControl.sub', 'Every setting of yours, in one place')} />
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: space.sm, height: 46, borderRadius: radius.pill, paddingHorizontal: space.l, backgroundColor: c.surface, borderWidth: sky.glass ? 1 : 0, borderColor: c.line, marginBottom: space.md }}>
        <Icon name="search" size={18} color={c.inkSoft} />
        <TextInput value={q} onChangeText={setQ} placeholder={$t('app.screens.VibeControl.search', 'Search settings')} placeholderTextColor={c.inkSoft} autoCorrect={false}
          accessibilityLabel={$t('app.screens.VibeControl.search', 'Search settings')} keyboardAppearance={sky.mode === 'light' ? 'light' : 'dark'} style={[type.body, { flex: 1, color: c.ink }]} />
      </View>
      {!groups.length ? <Text style={[type.bodySm, { color: c.inkSoft }]}>{$t('app.screens.VibeControl.no_match', 'No setting matches.')}</Text> : null}
      {groups.map((g, gi) => {
        const isOpen = !!q.trim() || open === g.key; const label = $t('app.screens.VibeControl.cat.' + g.key, CATEGORIES[g.n - 1][1]);
        return (
          <View key={g.key} style={{ borderBottomWidth: 1, borderBottomColor: c.line }}>
            <Pressable onPress={() => setOpen(isOpen && !q.trim() ? null : g.key)} accessibilityRole="button" accessibilityState={{ expanded: isOpen }}
              style={{ flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: 56 }}>
              <View style={{ width: 34, height: 34, borderRadius: radius.chip + 1, backgroundColor: c.surface2, alignItems: 'center', justifyContent: 'center' }}>
                <Icon name={(CATEGORY_ICON[g.key] ?? 'gear') as any} size={17} color={c.accent} /></View>
              <Text style={[type.bodySm, { flex: 1, color: c.ink }]}><Text style={[type.small, { color: c.inkSoft, fontWeight: '700' }]}>{gi + 1}. </Text>{label}</Text>
              <Icon name="chevron" size={16} color={c.inkSoft} />
            </Pressable>
            {isOpen ? g.sections.map(sec => (
              <View key={sec.id} style={{ paddingLeft: vsp(46), paddingBottom: space.sm }}>
                <Text style={[type.tiny, { color: c.inkSoft, marginTop: space.xs }]}>{PART(sec)}</Text>
                {sec.settings.map(x => {
                  const to = x.may ? OPENS[x.change] : undefined; const v = shown(x.value);
                  return <Pressable key={x.id} disabled={!to} onPress={to ? () => navigation.navigate(to[0], to[1]) : undefined} accessibilityRole={to ? 'button' : undefined}
                    style={{ minHeight: 44, justifyContent: 'center', paddingVertical: space.xs }}>
                    <Text style={[type.bodySm, { color: c.ink }]}>{x.name}</Text>
                    <Text style={[type.small, { color: c.inkSoft }]}>{x.may ? v : `${v ? v + ' · ' : ''}${WHY(x.why ?? '')}`}</Text>
                  </Pressable>;
                })}
              </View>
            )) : null}
          </View>
        );
      })}
    </Screen>
  );
}
