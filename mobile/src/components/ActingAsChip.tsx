// UX gap 9 (features.actingAsChip, OFF): a small name + picture chip on the main top bars and in the composer, so nobody posts
// from the wrong account. A tap opens the switcher (Five Faces), or Account mode for the creator profile. Switch OFF: nothing is drawn.
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { Avatar } from './UI';
import { Icon } from './Icon';
import { C, S, T } from '../theme/tokens';
import { call, online, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { sharedGet } from '../lib/sharedGet';
import { actingAs, type Acting } from '../lib/actingAs';
import { shownIdentity, type Identity } from '../lib/multiIdentity';

const K = 'app.components.ActingAsChip.';
const TEN_MIN = 600_000;
type Seen = { avatar: string | null; creator: { name: string; avatar: string | null } | null };
const seen = new Map<string, Seen>();      // per account and side: the chip keeps its picture between pages (no flash, no jump)

function useActing(side: 'glow' | 'hush'): Acting | null {
  const on = useSwitch('actingAsChip'), multi = useSwitch('multiIdentity');
  const accounts = useSession(s => s.accounts), activeId = useSession(s => s.activeId);
  const key = `${activeId}:${side}`; const [got, setGot] = useState<Seen | undefined>(() => seen.get(key));
  useEffect(() => {
    setGot(seen.get(key));
    if (!on || !activeId || !online()) return; let live = true;
    const prof = sharedGet<any>('actingAs:p:' + activeId, () => call<any>('GET', '/me/profile'), TEN_MIN).catch(() => null);
    const ident = side === 'glow' && multi ? sharedGet<Identity>('actingAs:i:' + activeId, () => call<Identity>('GET', '/me/identity'), TEN_MIN).catch(() => null) : Promise.resolve(null);
    Promise.all([prof, ident]).then(([p, i]) => {
      const c = i && shownIdentity(i) === 'creator' && i.creator ? { name: i.creator.name, avatar: i.creator.avatar } : null;
      const v: Seen = { avatar: (side === 'hush' ? p?.avatar_chat : p?.avatar_social) || p?.avatar_social || null, creator: c };
      seen.set(key, v); if (live && useSession.getState().activeId === activeId) setGot(v);
    });
    return () => { live = false; };
  }, [on, multi, key]);
  if (!on) return null;
  return actingAs(accounts, activeId, got?.creator ?? null, got?.avatar ?? null);
}

/** compact: the composer's line under its title; otherwise a row under the main top bar. */
export function ActingAsChip({ navigation, side = 'glow', compact }: { navigation: any; side?: 'glow' | 'hush'; compact?: boolean }) {
  const a = useActing(side);
  if (!a) return null;
  const P = side === 'hush' ? require('../chat/theme').CC : C;      // each side's own colours (live: read at draw time)
  const go = () => { try { navigation.navigate(a.kind === 'creator' ? 'AccountMode' : 'Accounts'); } catch { /* the page isn't in this app */ } };
  const label = (compact ? $t(K + 'posting_as', 'Posting as {name}') : $t(K + 'acting_as', 'You are {name}')).replace('{name}', a.name);
  return (
    <View style={{ flexDirection: 'row', marginBottom: compact ? S.sm : S.xs }}>
      <Pressable onPress={go} accessibilityRole="button" accessibilityLabel={`${label}. ${$t(K + 'tap_switch', 'Tap to switch')}`} hitSlop={6}
        style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 44, paddingLeft: 4, paddingRight: 12, borderRadius: 22, backgroundColor: P.surface, borderWidth: 1, borderColor: P.line, opacity: pressed ? 0.7 : 1, maxWidth: '100%' })}>
        <Avatar name={a.name} hue={a.hue} size={30} uri={a.avatar} />
        <View style={{ flexShrink: 1 }}>
          <Text style={[T.small, { color: P.ink, fontWeight: '700' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{label}</Text>
          {a.handle ? <Text style={[T.tiny, { color: P.inkSoft }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{a.kind === 'creator' ? $t(K + 'creator_profile', 'Creator profile') + ' · ' : ''}@{a.handle}</Text> : null}
        </View>
        <Icon name="chevron" size={14} color={P.inkSoft} />
      </Pressable>
    </View>
  );
}
