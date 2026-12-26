// R171 (vibeloop7, features.glowProfileTabs, OFF): my own Glow profile gets Saved and Liked tabs and a
// "My account / Public profile" switch. Saved (GET /me/library/saved) and Liked (GET /me/likes) are owner-only routes, and no
// setting shares them, so they never show on the public face or on anyone else's profile. The public face hides the owner's
// buttons; counts stay what the server sends (each author's own hide choices apply there).
import { t as $t, useSwitch } from '../lib/config';
import { flash } from '../lib/flash';
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { Mo } from '../lib/motionKit';
import { call, online } from '../lib/api';
import { S } from '../theme/tokens';
import { Segmented } from './UI';

import { extraTabs, type Face } from '../lib/glowTabs';
export type { Face };

export function useGlowTabs(tab: string, setTab: (t: any) => void, own: boolean) {
  const on = useSwitch('glowProfileTabs'); const [face, setFace] = useState<Face>('account');
  const [lists, setLists] = useState<Record<string, { items: any[] | null; err?: string; next?: number | null }>>({}); const [again, setAgain] = useState(0);
  const extra = extraTabs(on, face, own);
  useEffect(() => { if ((!on || !own) && (tab === 'saved' || tab === 'liked')) setTab('all'); }, [on, tab]);
  useEffect(() => { if (face === 'public' && (tab === 'saved' || tab === 'liked')) setTab('all'); }, [face, tab]);
  useEffect(() => {
    if (!on || !(extra as string[]).includes(tab) || !online()) return;
    setLists(x => ({ ...x, [tab]: { items: null } }));
    call<any>('GET', tab === 'saved' ? '/me/library/saved' : '/me/likes').then(r => setLists(x => ({ ...x, [tab]: { items: Array.isArray(r) ? r : r?.items ?? [], next: tab === 'liked' ? r?.nextCursor ?? null : null } })))
      .catch((e: any) => setLists(x => ({ ...x, [tab]: { items: [], err: e?.message || $t("app.components.GlowProfileTabs.not_loaded", "Could not load this list") } })));
  }, [on, tab, face, again]);
  const words: Record<string, string> = { saved: $t("app.components.GlowProfileTabs.saved", "Saved"), liked: $t("app.components.GlowProfileTabs.liked", "Liked") };
  const cur = (extra as string[]).includes(tab) ? lists[tab] : undefined;
  // the server gives 20 liked posts at a time
  const older = () => call<any>('GET', `/me/likes?cursor=${cur!.next}`).then(r => setLists(x => { const had = x.liked?.items ?? []; return { ...x, liked: { items: [...had, ...(r.items ?? []).filter((p: any) => !had.some(y => y.id === p.id))], next: r.nextCursor ?? null } }; }))
    .catch((e: any) => flash(e?.message || $t("app.components.GlowProfileTabs.not_loaded", "Could not load this list"), 'err'));
  return {
    on, face, setFace, publicFace: on && face === 'public',
    options: extra.map(k => ({ key: k, label: words[k] })),
    items: (extra as string[]).includes(tab) ? (cur?.items ?? []) : null,
    err: cur?.err, title: words[tab], older: cur?.next ? older : undefined, retry: () => setAgain(n => n + 1),
    loading: (extra as string[]).includes(tab) && online() && !cur?.err && !cur?.items,      // not read yet is not empty
  };
}

export function ProfileFace({ face, setFace }: { face: Face; setFace: (f: Face) => void }) {
  return <View style={{ marginTop: S.md }}><Mo motionKey="glow.r171_profile_face_switch" trigger={face}>
    <Segmented options={[{ key: 'account', label: $t("app.components.GlowProfileTabs.my_account", "My account") }, { key: 'public', label: $t("app.components.GlowProfileTabs.public_profile", "Public profile") }]} value={face} onChange={(k: any) => setFace(k)} />
  </Mo></View>;
}
