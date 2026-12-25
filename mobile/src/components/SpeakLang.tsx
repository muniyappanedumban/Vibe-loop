// The language a person speaks to RAJI in: one small line beside the microphone, and a tap shows the others. The choice is the same one as in RAJI settings.
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { langName, RAJI_LANGS } from '../lib/speechLang';
import { Chip } from './UI';
import { C, T } from '../theme/tokens';

export function SpeakLang({ lang, onPick }: { lang: string; onPick: (code: string) => void }) {
  const [open, setOpen] = useState(false); const line = $t('app.components.SpeakLang.line', 'You speak {lang}. Change').replace('{lang}', langName(lang) ?? 'English');
  return <View style={{ marginTop: 4 }}>
    <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} accessibilityLabel={line} onPress={() => setOpen(!open)} style={{ minHeight: 44, justifyContent: 'center', alignItems: 'center' }}><Text style={[T.small, { color: C.inkSoft, textAlign: 'center' }]}>{line}</Text></Pressable>
    {open ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, justifyContent: 'center' }}>{RAJI_LANGS.map(([code, name]) => <Chip key={code} label={name} active={code === lang} onPress={() => { setOpen(false); if (code !== lang) onPick(code); }} />)}</View> : null}
  </View>;
}
