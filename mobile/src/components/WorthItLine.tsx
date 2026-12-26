// The line under an opened Drop that names a product. Asked for only in the opened Drop, only while the switch is on; a 404 is nothing to show.
import { t as $t } from '../lib/config';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Pressable, Text } from 'react-native';
import { C, R, T } from '../theme/tokens';
import { call, online } from '../lib/api';
import { useConfig } from '../lib/config';
import { Ev } from '../lib/motionEvent';
import { Product } from '../lib/worthitApp';

export function WorthItLine({ postId, mine, navigation }: { postId: string; mine: boolean; navigation: any }) {
  const on = useConfig(s => s.cfg.features['glow.worthit'] === true); const [tap, setTap] = useState(0); const [p, setP] = useState<{ of: string; v: Product | null } | null>(null);
  useEffect(() => {
    let here = true; setP(null); if (!on || !online()) return;
    call<Product>('GET', `/posts/${postId}/worthit`).then(v => { if (here) setP({ of: postId, v }); }).catch((e: any) => { if (here && e?.status === 404) setP({ of: postId, v: null }); });
    return () => { here = false; };
  }, [on, postId]);
  if (!on || !p || p.of !== postId || (!p.v && !mine)) return null;
  return (
    <Ev motionKey="both.moment_worthit_01" kind="rise"><Pressable accessibilityRole="button" onPressIn={() => setTap(n => n + 1)} /* at the touch: the page opens over it on release */ onPress={() => navigation.navigate(p.v ? 'WorthIt' : 'WorthItEdit', { id: postId })}
      style={{ marginHorizontal: 14, marginTop: 10, padding: vsp(12), minHeight: 44, borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
      <Ev motionKey="both.moment_worthit_02" kind="wobble" when={tap > 0} trigger={tap}><Text style={T.tiny}>{$t("app.components.WorthItLine.worthit", "WORTHIT")}</Text></Ev><Text style={T.body} numberOfLines={2}>{p.v ? p.v.name : 'Name the product in this post'}</Text>
    </Pressable></Ev>
  );
}
