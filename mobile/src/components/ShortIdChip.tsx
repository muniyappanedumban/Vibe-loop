// R138: the person's 5-character LoopVib ID under their name. Shown only when the server gave one and features.short_id === true.
import { t as $t } from '../lib/config';
import { vfs } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Pressable, Text } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { C, S } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { isShortId, normSid, spokenSid } from '../lib/shortId';

export function ShortIdChip({ id, onCopied }: { id?: string | null; onCopied?: () => void }) {
  const on = useConfig(x => (x.cfg.features as any).short_id === true);
  if (!on || !id || !isShortId(id)) return null;
  const sid = normSid(id);
  return <Pressable accessibilityRole="button" accessibilityLabel={`LoopVib ID ${spokenSid(sid)}. Tap to copy.`} onPress={() => Clipboard.setStringAsync(sid).then(() => onCopied?.()).catch(() => {})}
    style={{ alignSelf: 'flex-start', flexDirection: 'row', alignItems: 'center', gap: S.xs, backgroundColor: C.night, borderRadius: 10, paddingHorizontal: S.sm, paddingVertical: S.xs, marginTop: S.sm, minHeight: 44 }}>
    <Text style={{ color: '#FFB13D', fontSize: vfs(10), fontWeight: '700' }}>{$t("app.components.ShortIdChip.loopvib_id", "LoopVib ID")}</Text>
    <Text style={{ color: '#FFFFFF', fontSize: vfs(18), fontWeight: '700', letterSpacing: 3, fontVariant: ['tabular-nums'] }}>{sid}</Text>
  </Pressable>;
}

/** One's own ID (GET /me): on the first page after the account opens, and in Settings. Another account's answer is never shown. */
export function MyShortId({ onCopied }: { onCopied?: () => void }) {
  const on = useConfig(x => (x.cfg.features as any).short_id === true); const account = useSession(s => s.activeId); const [mine, setMine] = useState<{ of: string; id: string | null } | null>(null);
  useEffect(() => { if (!on || !account || !online()) return; let live = true;
    call<any>('GET', '/me').then(r => { if (live && useSession.getState().activeId === account) setMine({ of: account, id: r?.shortId ?? null }); }).catch(() => {}); return () => { live = false; }; }, [on, account]);
  return mine && mine.of === account ? <ShortIdChip id={mine.id} onCopied={onCopied} /> : null;
}
