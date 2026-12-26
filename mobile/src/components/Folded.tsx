// vibeloop2 98cfdf2c (features.ai_abuse, OFF): a comment the server folded shows collapsed with its reason; one tap reveals it.
// The writer never sees their own comment folded (the server doesn't fold it for them).
import React, { useState } from 'react';
import { Text, type TextStyle, type StyleProp } from 'react-native';
import { t as $t } from '../lib/config';
import { C } from '../theme/tokens';
export type Fold = { reason?: string } | null | undefined;
/** spoils: it tells what comes later in the film (Handy answers, OFF); worked out on the phone. A reason of the server comes first. */
export function Folded({ folded: given, spoils, children, style }: { folded: Fold; spoils?: boolean; children: React.ReactNode; style?: StyleProp<TextStyle> }) {
  const [open, setOpen] = useState(false); const folded = given ?? (spoils ? { reason: $t('app.handy.live.later', 'This may tell what comes later') } : null);
  if (!folded || open) return <Text style={style}>{children}</Text>;
  return <Text style={[style, { color: C.inkSoft, fontStyle: 'italic' }]} accessibilityRole="button" accessibilityLabel={`${folded.reason || 'Hidden comment'}. Tap to see.`} onPress={() => setOpen(true)}>{folded.reason || 'Hidden'} · Tap to see</Text>;
}
