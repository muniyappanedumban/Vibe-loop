// Profile notes (owner OK 19 Dec, profileNotes OFF): a short line over the picture for 24 hours, everyone or only the Inner Circle.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, TextInput } from 'react-native';
import { C, S, vfs, vsp } from '../theme/tokens';
import { Icon } from './Icon';
import { Btn, Chip } from './UI';
import { call } from '../lib/api';
import { useFeature } from '../lib/config';

type Note = { text: string; audience: 'everyone' | 'close'; until: number } | null;
export function ProfileNote({ uid, own }: { uid: string; own?: boolean }) {
  const on = useFeature('profileNotes'); const [n, setN] = useState<Note>(null); const [edit, setEdit] = useState(false);
  const [txt, setTxt] = useState(''); const [aud, setAud] = useState<'everyone' | 'close'>('everyone'); const [err, setErr] = useState('');
  useEffect(() => { if (on && uid) call<{ note: Note }>('GET', `/users/${uid}/profile-note`).then(r => setN(r.note)).catch(() => {}); }, [on, uid]);
  if (!on || (!own && !n)) return null;
  const save = () => call<any>('PUT', '/me/profile-note', { text: txt.trim(), audience: aud }).then(r => { setN({ text: r.text, audience: r.audience, until: r.until }); setEdit(false); setErr(''); }).catch(e => setErr(e.message));
  const drop = () => call('DELETE', '/me/profile-note').then(() => { setN(null); setEdit(false); }).catch(e => setErr(e.message));
  if (own && edit) return <View style={{ marginTop: S.sm, gap: vsp(6) }}>
    <TextInput value={txt} onChangeText={setTxt} maxLength={60} placeholder={$t("app.components.ProfileNote.share_a_thought_for_24_hours", "Share a thought for 24 hours")} accessibilityLabel={$t("app.components.ProfileNote.your_note", "Your note")} style={{ borderWidth: 1, borderColor: C.line, borderRadius: 12, paddingHorizontal: S.sm, paddingVertical: vsp(8), fontSize: vfs(14), color: C.ink }} />
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(6), flexWrap: 'wrap' }}>
      <Chip label={$t("app.components.ProfileNote.everyone", "Everyone")} active={aud === 'everyone'} onPress={() => setAud('everyone')} /><Chip label={$t("app.components.ProfileNote.inner_circle", "Inner Circle")} active={aud === 'close'} onPress={() => setAud('close')} />
      <Btn small title={$t("app.components.ProfileNote.share", "Share")} disabled={!txt.trim()} onPress={save} />{n ? <Btn small kind="ghost" title={$t("app.components.ProfileNote.remove", "Remove")} onPress={drop} /> : null}<Btn small kind="ghost" title={$t("app.components.ProfileNote.cancel", "Cancel")} onPress={() => setEdit(false)} /></View>
    {err ? <Text style={{ color: C.danger, fontSize: vfs(12) }}>{err}</Text> : null}</View>;
  return <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} disabled={!own} onPress={() => { setTxt(n?.text ?? ''); setAud(n?.audience ?? 'everyone'); setEdit(true); }} accessibilityRole={own ? 'button' : 'text'} accessibilityLabel={n ? `Note: ${n.text}` : 'Add a note'}
    style={{ alignSelf: 'flex-start', marginTop: S.sm, minHeight: 36, flexDirection: 'row', alignItems: 'center', gap: vsp(6), paddingHorizontal: S.sm, borderRadius: 18, backgroundColor: C.violetSoft }}>
    <Icon name={n?.audience === 'close' ? 'users' : 'chat'} size={16} color={C.violet} />
    <Text numberOfLines={2} style={{ fontSize: vfs(13), fontWeight: '600', color: n ? C.ink : C.inkSoft, maxWidth: 260 }}>{n ? n.text : 'Add a note'}</Text></Pressable>;
}

/** Settings row: see other people's notes or not (each person's own choice). */
export function ProfileNotesPref({ Row, Toggle }: { Row: any; Toggle: any }) {
  const on = useFeature('profileNotes'); const [v, setV] = useState<boolean | null>(null);
  useEffect(() => { if (on) call<{ show: boolean }>('GET', '/me/profile-note/pref').then(r => setV(r.show)).catch(() => {}); }, [on]);
  if (!on || v === null) return null;
  return <Row icon="chat" title={$t("app.components.ProfileNote.see_profile_notes", "See profile notes")} sub={$t("app.components.ProfileNote.short_24_hour_lines_over_people_s_pictur", "Short 24-hour lines over people's pictures")} right={<Toggle value={v} label={$t("app.components.ProfileNote.see_profile_notes", "See profile notes")} onChange={(x: boolean) => { setV(x); call('PUT', '/me/profile-note/pref', { show: x }).catch(() => setV(!x)); }} />} />;
}
