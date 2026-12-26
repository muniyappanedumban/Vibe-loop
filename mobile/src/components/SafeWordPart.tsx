// The safe word on the page of the trusted contacts (features.safeWord, OFF): the word, whether it can work at all, and what became of the last alarm.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { clockTime } from '../lib/locale';
import { LEAST, getSafeWord, norm, sendAlarm, setSafeWord, useAlarm } from '../lib/safeWord';
import { C, S, T, vfs, vsp } from '../theme/tokens';
import { Btn, Card } from './UI';

const K = 'app.screens.TrustedContacts.';
type Mine = { id: string; at: number; nobodyTold?: boolean; people: { user: { id: string; name: string }; status: string | null; told?: boolean }[] };
/** chosen: how many trusted contacts there are; null while the page still reads them. */
export function SafeWordPart({ chosen, show }: { chosen: number | null; show: (m: string, bad?: 'err') => void }) {
  const [word, setWord] = useState(''), [was, setWas] = useState(''), [mine, setMine] = useState<Mine | null>(null), [busy, setBusy] = useState(false); const a = useAlarm(s => s.a);
  useEffect(() => { getSafeWord().then(w => { setWord(w ?? ''); setWas(w ?? ''); }); }, []);
  const look = useCallback(() => { sendAlarm(); call<{ mine: Mine | null }>('GET', '/safe-circle').then(r => setMine(r.mine)).catch(() => setMine(null)); }, []);      // 404: nothing runs
  useFocusEffect(look); useEffect(() => { if (a?.state === 'sent') look(); }, [a?.state, a?.at, look]);
  const short = !!norm(word) && norm(word).length < LEAST, changed = norm(word) !== norm(was);
  const save = async () => { if (short || !changed) return; try { await setSafeWord(word); setWas(word); show($t(K + 'saved', 'Saved')); } catch { show($t('app.ux6.not_saved', 'Not saved. Try again.'), 'err'); } };
  const end = async () => { if (busy || !mine) return; setBusy(true); try { await call('POST', `/safe-circle/${mine.id}/end`); setMine(null); show($t(K + 'ended', 'They were told that you are fine.')); } catch (e: any) { show(e?.message || $t('app.ux6.not_sent', 'Not sent. Try again.'), 'err'); } finally { setBusy(false); } };
  const says = (p: Mine['people'][0]) => (p.status === 'coming' ? $t(K + 'coming', 'is coming') : p.status === 'here' ? $t(K + 'here', 'is with you') : p.told ? $t(K + 'told', 'was told') : $t(K + 'telling', 'not told yet'));
  const line = a?.state === 'wait' ? $t(K + 'waits', 'Your alarm of {t} waits for a connection. It is sent by itself.') : a?.state === 'nobody' ? $t(K + 'nobody', 'You used your safe word at {t}, but nobody was told: no trusted contact is chosen.') : a?.state === 'late' ? $t(K + 'late', 'Your alarm of {t} could not be sent.') : null;
  return <View style={{ gap: vsp(6) }}>
    <Text style={T.body}>{$t(K + 'safe_word', 'Safe word: if you send exactly this word in any chat, your trusted contacts are told you may need help. It stays on this phone.')}</Text>
    <TextInput value={word} onChangeText={setWord} onEndEditing={save} autoCapitalize="none" autoCorrect={false} maxLength={40} accessibilityLabel={$t(K + 'safe_word_ph', 'A word you would not type by chance')} placeholder={$t(K + 'safe_word_ph', 'A word you would not type by chance')} placeholderTextColor={C.inkSoft} style={[T.body, { borderWidth: 1, borderColor: short ? C.danger : C.line, borderRadius: 12, padding: vsp(12), fontSize: vfs(16) }]} />
    {short ? <Text style={[T.small, { color: C.danger }]}>{$t(K + 'short', 'At least {n} letters.').replace('{n}', String(LEAST))}</Text> : null}
    {changed && !short ? <Btn small title={$t(K + 'save_word', 'Save the word')} onPress={save} style={{ alignSelf: 'flex-start' }} /> : null}
    {norm(was) && chosen === 0 ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{$t(K + 'no_one', 'Nobody would be told yet. Choose at least one friend above.')}</Text> : null}
    {line && a ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{line.replace('{t}', clockTime(a.at))}</Text> : null}
    {mine ? <Card style={{ borderColor: C.danger, marginTop: S.xs }}><Text style={T.h3}>{$t(K + 'asked', 'You asked for help at {t}').replace('{t}', clockTime(mine.at))}</Text>
      {mine.nobodyTold ? <Text style={[T.body, { color: C.danger }]}>{$t(K + 'nobody_told', 'Nobody has been told yet. In danger, call 112.')}</Text> : null}
      {mine.people.map(p => <Text key={p.user.id} style={T.small}>{`${p.user.name} ${says(p)}`}</Text>)}
      <Btn small title={$t(K + 'fine', 'I am fine now')} disabled={busy} onPress={end} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></Card> : null}
  </View>;
}
