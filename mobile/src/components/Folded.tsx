// vibeloop2 98cfdf2c (features.ai_abuse, OFF): a comment the server folded shows collapsed with its reason; one tap reveals it.
// The writer never sees their own comment folded (the server doesn't fold it for them).
import React, { useState } from 'react';
import { Text, type TextStyle, type StyleProp } from 'react-native';
import { C } from '../theme/tokens';
export type Fold = { reason?: string } | null | undefined;
export function Folded({ folded, children, style }: { folded: Fold; children: React.ReactNode; style?: StyleProp<TextStyle> }) {
  const [open, setOpen] = useState(false);
  if (!folded || open) return <Text style={style}>{children}</Text>;
  return <Text style={[style, { color: C.inkSoft, fontStyle: 'italic' }]} accessibilityRole="button" accessibilityLabel={`${folded.reason || 'Hidden comment'}. Tap to see.`} onPress={() => setOpen(true)}>{folded.reason || 'Hidden'} · Tap to see</Text>;
}
