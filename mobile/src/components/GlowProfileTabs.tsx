// R171 (vibeloop7, features.glowProfileTabs, OFF): my own Glow profile gets Saved and Liked tabs and a
// "My account / Public profile" switch. Saved (GET /me/library/saved) and Liked (GET /me/likes) are owner-only routes, and no
// setting shares them, so they never show on the public face or on anyone else's profile. The public face hides the owner's
// buttons; counts stay what the server sends (each author's own hide choices apply there).
import { t as $t, useSwitch } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Mo } from '../lib/motionKit';
import { call, online } from '../lib/api';
import { S } from '../theme/tokens';
import { Segmented } from './UI';

export type Face = 'account' | 'public';
export const OWNER_TABS = ['saved', 'liked'] as const;
/** Which extra tabs show: only on my own profile, only on the account face, only with the switch on. */
export const extraTabs = (on: boolean, face: Face, own: boolean) => (on && own && face === 'account' ? [...OWNER_TABS] : []);

export function useGlowTabs(tab: string, setTab: (t: any) => void) {
  const on = useSwitch('glowProfileTabs'); const [face, setFace] = useState<Face>('account');
  const [lists, setLists] = useState<Record<string, { items: any[] | null; err?: string }>>({});
  const extra = extraTabs(on, face, true);
  useEffect(() => { if (!on && (tab === 'saved' || tab === 'liked')) setTab('all'); }, [on, tab]);
  useEffect(() => { if (face === 'public' && (tab === 'saved' || tab === 'liked')) setTab('all'); }, [face, tab]);
  useEffect(() => {
    if (!on || !(extra as string[]).includes(tab) || !online()) return;
    setLists(x => ({ ...x, [tab]: { items: null } }));
    call<any>('GET', tab === 'saved' ? '/me/library/saved' : '/me/likes').then(r => setLists(x => ({ ...x, [tab]: { items: Array.isArray(r) ? r : r?.items ?? [] } })))
      .catch((e: any) => setLists(x => ({ ...x, [tab]: { items: [], err: e?.message || $t("app.components.GlowProfileTabs.not_loaded", "Could not load this list") } })));
  }, [on, tab, face]);
  const words: Record<string, string> = { saved: $t("app.components.GlowProfileTabs.saved", "Saved"), liked: $t("app.components.GlowProfileTabs.liked", "Liked") };
  const cur = (extra as string[]).includes(tab) ? lists[tab] : undefined;
  return {
    on, face, setFace, publicFace: on && face === 'public',
    options: extra.map(k => ({ key: k, label: words[k] })),
    items: (extra as string[]).includes(tab) ? (cur?.items ?? []) : null,
    err: cur?.err, title: words[tab],
  };
}

export function ProfileFace({ face, setFace }: { face: Face; setFace: (f: Face) => void }) {
  return <View style={{ marginTop: S.md }}><Mo motionKey="glow.r171_profile_face_switch" trigger={face}>
    <Segmented options={[{ key: 'account', label: $t("app.components.GlowProfileTabs.my_account", "My account") }, { key: 'public', label: $t("app.components.GlowProfileTabs.public_profile", "Public profile") }]} value={face} onChange={(k: any) => setFace(k)} />
  </Mo></View>;
}
