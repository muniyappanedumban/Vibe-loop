// Sealed view-once (features.sealedViewOnce, OFF): what the receiver sees, once. The words can't be selected or copied,
// photos open only here (never in the viewer that can save them). Closing it drops the copy on this phone.
import { vfs } from '../theme/tokens';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { SealedBubble } from './SealedBubble';
import type { SealedFile } from './sealMediaCore';
import { CBtn, CChip, ct } from './ui';
import { CC } from './theme';

const CATS = [['harassment', 'Harassment'], ['scam', 'Scam or fraud'], ['intimate_imagery', 'Intimate images'], ['self_harm', 'Self-harm concern'], ['other', 'Something else']] as const;

export function SealedOnceView({ text, media, style, onClose, onReport }: { text: string; media: SealedFile[]; style: any; onClose: () => void; onReport: (category: string) => void }) {
  const [asking, setAsking] = useState(false);
  return (
    <View style={style} accessibilityViewIsModal>
      <Text style={ct.h3} accessibilityRole="header">{$t('app.chat.SealedOnceView.title', 'View once')}</Text>
      {media.length ? <SealedBubble files={media} me={false} onOpen={() => {}} /> : null}
      {text ? <Text selectable={false} style={{ marginVertical: 8, fontSize: vfs(16), color: CC.ink }}>{text}</Text> : null}
      <Text style={[ct.small, { marginBottom: 8 }]}>{$t('app.chat.SealedOnceView.gone', 'This closes for good. It can’t be copied, saved or forwarded, and the server copy is already deleted.')}</Text>
      {asking ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 }}>
        <Text style={ct.small}>{$t('app.chat.SealedOnceView.report_copy', 'A copy of what you see now goes to LoopVib safety staff with the report.')}</Text>
        {CATS.map(([k, l]) => <CChip key={k} label={l} onPress={() => onReport(k)} />)}</View> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
        {!asking ? <CBtn small kind="ghost" title={$t('app.chat.SealedOnceView.report', 'Report')} onPress={() => setAsking(true)} /> : null}
        <CBtn small title={$t('app.chat.SealedOnceView.close', 'Close')} onPress={onClose} />
      </View>
    </View>);
}
