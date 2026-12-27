/* L1257 Script Together (features.scriptTogether, strict OFF via needs() in App.tsx): write a video script with the editors on your
   creator team. A save that comes after somebody else's newer save is never lost: both are shown and the writer picks.
   Server: backend/app/script_together.py. */
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t } from '../lib/config';
import { onEvent } from '../lib/realtime';
import { Btn, Card, Field, Header, LoadState, Screen } from '../components/UI';
import { C, S, T } from '../theme/tokens';

type Head = { owner: string; id: string; title: string; version: number; at: number };
type Full = Head & { text: string; by: string; mine: boolean; log: { by: string; at: number; version: number }[] };

export function ScriptTogether() {
  const [list, setList] = useState<{ mine: Head[]; shared: Head[] } | null>(null); const [open, setOpen] = useState<Full | null>(null);
  const [text, setText] = useState(''); const [title, setTitle] = useState(''); const [clash, setClash] = useState<{ text: string; version: number } | null>(null);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [bad, setBad] = useState<string | null>(null); const load = () => { setBad(null); if (online()) call<any>('GET', '/scripts').then(setList).catch((e: any) => setBad(e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again."))); };
  useEffect(load, []);
  const show = (h: Head) => call<Full>('GET', `/scripts/${h.owner}/${h.id}`).then(f => { setOpen(f); setText(f.text); setClash(null); setMsg(null); }).catch(() => setMsg($t('app.screens.ScriptTogether.gone', 'That script isn’t available.')));
  useEffect(() => { const off = onEvent('script', (e: any) => { if (open && e.owner === open.owner && e.id === open.id && e.version > open.version && text === open.text) show(open); }); return () => { off(); }; }, [open, text]);
  const save = (version: number) => { if (!open) return; setBusy(true); setMsg(null);
    call<Head>('PUT', `/scripts/${open.owner}/${open.id}`, { text, version })
      .then(h => { setOpen({ ...open, ...h, text }); setClash(null); setMsg($t('app.screens.ScriptTogether.saved', 'Saved')); load(); })
      .catch((e: any) => { const l = e?.detail?.latest ?? e?.body?.detail?.latest; if (l) setClash(l); else setMsg(e?.message ?? $t('app.screens.ScriptTogether.not_saved', 'Not saved. Try again.')); })
      .finally(() => setBusy(false)); };
  const create = () => { setBusy(true); call<Head>('POST', '/scripts', { title: title.trim() }).then(h => { setTitle(''); load(); show(h); }).catch((e: any) => setMsg(e?.message ?? '')).finally(() => setBusy(false)); };

  if (open) return <Screen>
    <Header title={open.title} sub={$t('app.screens.ScriptTogether.edit_sub', 'Everyone on your team with the editor role can write here.')} />
    <Card>
      <Field label={$t('app.screens.ScriptTogether.script', 'Script')} value={text} onChangeText={setText} multiline style={{ minHeight: 220, textAlignVertical: 'top' }} />
      {clash ? <View style={{ gap: S.sm }}>
        <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{$t('app.screens.ScriptTogether.clash', 'Someone saved a newer version. Keep yours or take theirs.')}</Text>
        <Text style={T.small} numberOfLines={6}>{clash.text}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
          <Btn small title={$t('app.screens.ScriptTogether.keep_mine', 'Keep mine')} disabled={busy} onPress={() => save(clash.version)} />
          <Btn small kind="ghost" title={$t('app.screens.ScriptTogether.take_theirs', 'Take theirs')} onPress={() => { setText(clash.text); setOpen({ ...open, text: clash.text, version: clash.version }); setClash(null); }} />
        </View>
      </View> : <Btn title={$t('app.screens.ScriptTogether.save', 'Save')} disabled={busy || text === open.text} onPress={() => save(open.version)} />}
      {msg ? <Text style={[T.small, { marginTop: S.sm }]}>{msg}</Text> : null}
      <Btn small kind="ghost" title={$t('app.screens.ScriptTogether.back', 'All scripts')} onPress={() => { setOpen(null); load(); }} style={{ marginTop: S.sm }} />
    </Card>
  </Screen>;

  const row = (h: Head) => <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} key={h.owner + h.id} accessibilityRole="button" onPress={() => show(h)} style={{ paddingVertical: S.sm }}>
    <Text style={T.body}>{h.title}</Text></Pressable>;
  return <Screen>
    <Header title={$t('app.screens.ScriptTogether.title', 'Script Together')} sub={$t('app.screens.ScriptTogether.sub', 'Write video scripts with your creator team.')} />
    <Card>
      <Field label={$t('app.screens.ScriptTogether.new', 'New script title')} value={title} onChangeText={setTitle} />
      <Btn small title={$t('app.screens.ScriptTogether.create', 'Create')} disabled={busy || !title.trim()} onPress={create} />
    </Card>
    <Card><Text style={T.h3}>{$t('app.screens.ScriptTogether.mine', 'My scripts')}</Text>{bad || !list ? <LoadState loading={!bad} err={bad} onRetry={load} offline={!online()} /> : null}{list && !list.mine.length && !bad ? <Text style={T.small}>{$t('app.screens.ScriptTogether.none', 'None yet. Write a title above and tap Create.')}</Text> : list?.mine.map(row)}</Card>
    {list?.shared.length ? <Card><Text style={T.h3}>{$t('app.screens.ScriptTogether.shared', 'Scripts I help write')}</Text>{list.shared.map(row)}</Card> : null}
    {msg ? <Text style={T.small}>{msg}</Text> : null}
  </Screen>;
}
