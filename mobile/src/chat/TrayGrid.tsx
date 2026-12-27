// The Hush compose tray as one grid of tools (features.trayGrid). Tap a tool to open it below; "Edit" lets the person hide tools
// for themselves (their own switch); the admin's per-tool switch still decides what exists. Light, dark and glass via CC / Skyline.
import { vfs } from '../theme/tokens';
import { usePageWindow } from '../lib/pageWidth';
import React from 'react';
import { liveSheet } from '../theme/liveSheet';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { ChatIcon } from './ChatIcon';
import { CC } from './theme';
import { useSkyline } from '../theme/skylineHooks';
import { S } from '../theme/tokens';
import { t as $t } from '../lib/config';
import type { TrayTool } from './trayTools';
import { skyName } from '../lib/lexicon';

export function TrayGrid({ tiles, picked, hidden, editing, onPick, onToggle, onEdit }: {
  tiles: TrayTool[]; picked: string | null; hidden: ReadonlySet<string>; editing: boolean;
  onPick: (id: string) => void; onToggle: (id: string) => void; onEdit: () => void;
}) {
  const sky = useSkyline('hush'); const { width } = usePageWindow();
  const per = width >= 600 ? 8 : 4;                                   // tablet: one row of eight; phone (360/412): rows of four
  const accent = sky?.c.accent ?? CC.teal; const ink = sky?.c.ink ?? CC.ink; const soft = sky?.c.inkSoft ?? CC.inkSoft;
  const tileBg = sky?.c.surface2 ?? CC.surface;
  return (
    <View>
      <View style={st.grid}>
        {tiles.map(t => {
          const off = hidden.has(t.id); const on = picked === t.id && !editing;
          const raw = $t(`app.chat.TrayGrid.${t.id.replace('-', '_')}`, t.label); const label = sky ? skyName(raw) : raw;   // plain names under Skyline (Future Drop → Send Later)
          return (
            <Pressable key={t.id} accessibilityRole={editing ? 'switch' : 'button'} accessibilityState={editing ? { checked: !off } : { selected: on }}
              accessibilityLabel={editing ? `${label}: ${off ? $t('app.chat.TrayGrid.hidden', 'hidden') : $t('app.chat.TrayGrid.shown', 'shown')}` : label}
              onPress={() => (editing ? onToggle(t.id) : onPick(t.id))} hitSlop={4}
              style={[st.tile, { width: `${100 / per}%` as any, opacity: off ? 0.35 : 1 }]}>
              <View style={[st.icon, { backgroundColor: on ? accent : tileBg, borderColor: on ? accent : 'transparent' }]}>
                <ChatIcon name={editing ? (off ? 'eye' : 'check') : t.icon} size={22} color={on ? '#FFFFFF' : ink} />
              </View>
              <Text style={[st.lbl, { color: on ? accent : soft }]} numberOfLines={2} maxFontSizeMultiplier={1.3}>{label}</Text>
            </Pressable>
          );
        })}
      </View>
      <Pressable onPress={onEdit} accessibilityRole="button" style={st.edit} hitSlop={8}>
        <Text style={[st.editT, { color: accent }]}>{editing ? $t('app.chat.TrayGrid.done', 'Done') : $t('app.chat.TrayGrid.edit', 'Edit my tray')}</Text>
      </Pressable>
    </View>
  );
}

const st = liveSheet(() => StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', marginHorizontal: -S.xs },
  tile: { alignItems: 'center', paddingHorizontal: S.xs, paddingVertical: S.sm, gap: S.xs },
  icon: { width: 48, height: 48, borderRadius: 16, alignItems: 'center', justifyContent: 'center', borderWidth: 1.5 },
  lbl: { fontSize: vfs(12), lineHeight: 18, textAlign: 'center', fontWeight: '600' },
  edit: { alignSelf: 'flex-end', paddingVertical: S.xs, paddingHorizontal: S.sm },
  editT: { fontSize: vfs(13), lineHeight: 19, fontWeight: '600' },
}));
