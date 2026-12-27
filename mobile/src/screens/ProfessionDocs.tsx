// Audit #37 (vl5, 13 Dec): profession documents. Reads the existing trust routes: GET /trust/professions, GET/PUT /me/trust/profession.
// Strict OFF: features.trust and features.professionPlans must both be true. Only my own profession's documents are shown (R128/R129).
import { EmptyArt } from '../components/EmptyArt';
import { BirthDateCard } from '../components/BirthDateCard';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card, Chip, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call, online, useSession } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';

type Prof = { id: string; label: string };
type Mine = { profession: Prof | null; items: { item: string; level: string; have: boolean; from?: string }[] };
export const profOn = (x: any) => x.cfg.features.trust === true && x.cfg.features.professionPlans === true;
const LEVEL: Record<string, string> = { needed: 'Needed', optional: 'Optional', hidden: 'Not asked' };

export function ProfessionDocs() {
  const on = useConfig(profOn); const account = useSession(s => s.activeId); const { toast, show } = useToast();
  const [list, setList] = useState<Prof[] | null>(null); const [mine, setMine] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [age, setAge] = useState(false); const asked = useRef(0);
  const load = () => { if (!on) return; if (!online()) { setErr($t('app.screens.ProfessionDocs.offline', 'Connect to the internet to see this.')); return; } const n = ++asked.current; setErr(null);
    Promise.all([call<Prof[]>('GET', '/trust/professions'), call<Mine>('GET', '/me/trust/profession')])
      .then(([l, m]) => { if (n === asked.current) { setList(l); setMine(m); setAge(false); } }).catch(e => { if (n === asked.current) { setErr(e.message); setAge(e.status === 403); } }); };
  useEffect(() => { setList(null); setMine(null); load(); return () => { asked.current++; }; }, [on, account]);
  if (!on) return <Screen><Header title={$t('app.screens.ProfessionDocs.title', 'Profession documents')} /><OffNote text={$t('app.screens.ProfessionDocs.off', 'This isn’t available yet.')} of={['trust', 'professionPlans']} /></Screen>;
  const pick = async (id: string | null) => { if (busy) return; setBusy(true); try { await call('PUT', '/me/trust/profession', { id }); show($t('app.screens.ProfessionDocs.saved', 'Saved')); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const cur = mine?.profession?.id ?? null;
  return <Screen>
    <Header title={$t('app.screens.ProfessionDocs.title', 'Profession documents')} sub={$t('app.screens.ProfessionDocs.sub', 'Only people in your profession are asked for these')} />
    {age ? <><LoadState empty={err ?? ''} /><BirthDateCard show={show} saved={load} /></> : <LoadState loading={!list && !err} err={err} onRetry={load} />}
    {list ? <Card style={{ marginBottom: S.md }}>
      <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.screens.ProfessionDocs.your_profession', 'Your profession')}</Text>
      <Text style={T.body}>{mine?.profession?.label ?? $t('app.screens.ProfessionDocs.none', 'Not set')}</Text>
      <Text style={[T.small, { marginTop: S.md }]}>{$t('app.screens.ProfessionDocs.choose', 'Choose one')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {list.map(p => <Chip key={p.id} label={p.label} active={cur === p.id} onPress={() => pick(p.id)} />)}
        {cur ? <Chip label={$t('app.screens.ProfessionDocs.clear', 'Clear my profession')} onPress={() => pick(null)} /> : null}
      </View>
    </Card> : null}
    {mine?.profession ? <Card>
      {mine.items.length ? mine.items.map(i => <Row key={i.item} icon={i.have ? 'check' : 'shield'} title={i.item.replace(/_/g, ' ')} sub={`${LEVEL[i.level] ?? i.level}${i.have ? ' · ' + $t('app.screens.ProfessionDocs.added', 'added') : ''}${i.from ? ' · ' + i.from : ''}`} />)
        : <><EmptyArt k="both.r132_screen_pro_verify_empty_art" icon="shield" /><Text style={T.small}>{$t('app.screens.ProfessionDocs.no_items', 'Nothing is asked for this profession.')}</Text></>}
    </Card> : null}
    {toast}
  </Screen>;
}
