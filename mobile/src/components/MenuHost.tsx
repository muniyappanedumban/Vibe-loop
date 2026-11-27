// EM-05 server-driven menus (vibeloop3 #354, config key `menus`): the floating action button and the quick-action menu.
// Items open app screens (unknown names fall back safely via RouteGuard) or https links on the admin's allowed domains.
// Absent config → nothing rendered, so today's app is unchanged until an admin turns these on.
import React, { useState } from 'react';
import { View, Text, Pressable, Modal, Linking } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Icon } from './Icon';
import { useConfig } from '../lib/config';
import { useRoute as useAppRoute, SENSITIVE } from '../lib/guard';

type Item = { key: string; label: string; icon?: string; route?: string; url?: string; enabled?: boolean; order?: number; module?: string };
const label = (strings: Record<string, string> | undefined, list: string, it: Item) => strings?.[`menu.${list}.${it.key}`] ?? it.label;

export function safeUrl(url: string, allowed: string[] | undefined): boolean {
  try { const u = new URL(url); return u.protocol === 'https:' && !!allowed?.some(d => u.hostname === d || u.hostname.endsWith('.' + d)); } catch { return false; }
}

export function MenuHost({ navigate }: { navigate: (route: string) => void }) {
  const menus = useConfig(s => (s.cfg as any).menus) as { floating?: { enabled?: boolean; label?: string; icon?: string; route?: string }; quick?: Item[]; allowedDomains?: string[] } | undefined;
  const strings = useConfig(s => (s.cfg as any).languages?.strings) as Record<string, string> | undefined;
  const route = useAppRoute(s => s.name); const module = useAppRoute(s => s.module);
  const [open, setOpen] = useState(false);
  const f = menus?.floating; const quick = (menus?.quick ?? []).filter(i => i.enabled !== false && (!i.module || i.module === (module === 'chat' ? 'hush' : 'glow'))).sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
  if (!f?.enabled || (route && SENSITIVE.has(route))) return null;  // never over calls, sign-in, payments, security
  const go = (it: Item) => { setOpen(false); if (it.url) { if (safeUrl(it.url, menus?.allowedDomains)) Linking.openURL(it.url).catch(() => {}); } else if (it.route) navigate(it.route); };
  return (
    <>
      <Pressable onPress={() => (quick.length ? setOpen(true) : f.route && navigate(f.route))} accessibilityRole="button" accessibilityLabel={f.label ?? 'Quick actions'}
        style={{ position: 'absolute', right: 18, bottom: 100, width: 56, height: 56, borderRadius: 28, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center', elevation: 6 }}>
        <Icon name={(f.icon as any) ?? 'plus'} size={24} color="#fff" />
      </Pressable>
      <Modal transparent visible={open} animationType="fade" onRequestClose={() => setOpen(false)}>
        <Pressable style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.35)', justifyContent: 'flex-end' }} onPress={() => setOpen(false)}>
          <View style={{ backgroundColor: C.surface, borderTopLeftRadius: 22, borderTopRightRadius: 22, padding: S.lg }}>
            <Text style={[T.h3, { marginBottom: 8 }]}>{f.label ?? 'Quick actions'}</Text>
            {quick.map(it => <Pressable key={it.key} onPress={() => go(it)} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 12 }}>
              <Icon name={(it.icon as any) ?? 'spark'} size={20} color={C.violet} /><Text style={T.body}>{label(strings, 'quick', it)}</Text></Pressable>)}
          </View>
        </Pressable>
      </Modal>
    </>
  );
}
