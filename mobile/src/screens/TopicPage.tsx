// R187: a hashtag's page (features.topicPages, OFF): GET /topics/{tag}, newest posts the viewer may see, "Load more" by the server's cursor.
import React, { useEffect, useRef, useState } from 'react';
import { Text } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Screen, Header, Card, Chip, Row } from '../components/UI';
import { T } from '../theme/tokens';

const K = 'app.screens.TopicPage.';
type Page = { topic: string; items: any[]; next: string | null };

export function TopicPage({ navigation, route }: any) {
  const on = useConfig(s => (s.cfg.features as any).topicPages === true);
  const tag = String(route?.params?.tag ?? '').replace(/^#/, '').slice(0, 60);
  const [items, setItems] = useState<any[]>([]); const [next, setNext] = useState<string | null>(null);
  const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const live = useRef(true);
  const load = (cursor: string | null) => { if (!on || !tag || busy) return; setBusy(true); setErr('');
    call<Page>('GET', `/topics/${encodeURIComponent(tag)}${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}`)
      .then(p => { if (!live.current) return; setItems(xs => { const had = new Set(xs.map(x => x.id)); return [...xs, ...p.items.filter(x => !had.has(x.id))]; }); setNext(p.next); })
      .catch(e => { if (live.current) setErr(e.message); }).finally(() => { if (live.current) setBusy(false); }); };
  useEffect(() => { live.current = true; setItems([]); setNext(null); load(null); return () => { live.current = false; }; }, [tag, on]);
  if (!on) return <Screen><Header title={`#${tag}`} /><Text style={T.small}>{$t(K + 'off', 'Not available yet.')}</Text></Screen>;
  return (
    <Screen>
      <Header title={`#${tag}`} />
      {err ? <Text style={T.small}>{err}</Text> : null}
      {!busy && !err && !items.length ? <Card><Text style={T.body}>{$t(K + 'none', 'No posts with this tag yet.')}</Text></Card> : null}
      {items.map(x => <Row key={x.id} title={String(x.text ?? '').slice(0, 80) || $t(K + 'post', 'Post')} sub={x.author?.handle ?? x.handle}
        onPress={() => navigation.navigate('PostDetail', { id: x.id })} />)}
      {next ? <Chip label={busy ? $t(K + 'loading', 'Loading…') : $t(K + 'more', 'Load more')} onPress={() => load(next)} /> : null}
    </Screen>
  );
}
