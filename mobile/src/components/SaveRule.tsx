// "Others can save this": the author's choice for one Drop, and the save row other people get once it is on. Switch features.mediaDownloads (OFF). Server: media_rights.py.
import React, { useEffect, useState } from 'react';
import { Pressable, Text } from 'react-native';
import { C, S } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { Icon } from './Icon';

export function SaveRule({ id, own, onSave, onError }: { id: string; own: boolean; onSave: () => void; onError: (m: string) => void }) {
  const [on, setOn] = useState<boolean | null>(null); const [busy, setBusy] = useState(false); const path = `/posts/${encodeURIComponent(id)}/download-settings`;
  useEffect(() => { let live = true; setOn(null); call<{ downloads: boolean }>('GET', path).then(r => { if (live) setOn(r.downloads); }).catch(() => {}); return () => { live = false; }; }, [path]);
  if (on === null || (!own && !on)) return null;
  const flip = () => { if (busy) return; setBusy(true); call<{ downloads: boolean }>('PUT', path, { downloads: !on }).then(r => setOn(r.downloads)).catch(e => onError(e?.message ?? $t("app.components.SaveRule.failed", "Not changed. Try again."))).finally(() => setBusy(false)); };
  return <Pressable onPress={own ? flip : onSave} disabled={busy} accessibilityRole={own ? 'switch' : 'button'} accessibilityState={own ? { checked: on, busy } : undefined} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: S.md, paddingVertical: 11, minHeight: 44 }}>
    <Icon name="download" size={16} color={C.ink} />
    <Text style={{ fontWeight: '700', color: C.ink, flex: 1 }}>{!own ? $t("app.components.SaveRule.save", "Save to my phone") : on ? $t("app.components.SaveRule.stop", "Stop others from saving this") : $t("app.components.SaveRule.allow", "Let others save this")}</Text>
  </Pressable>;
}
