import { useEffect, useRef } from 'react';
import { Platform } from 'react-native';
import { t as $t, useFeature } from '../lib/config';
import { confirm } from '../lib/dialog';
import { chatTakes, hold } from '../lib/givenFiles';
/** `to`: the open chat's name; null = closed or locked. A pasted picture is never sent at once: the person is asked first. */
export function useGivenFiles(to: string | null, send: () => void) {
  const on = useFeature('webDragDrop') && Platform.OS === 'web'; const go = useRef(send); go.current = send;
  useEffect(() => (on && to !== null ? chatTakes(async list => {
    const ok = await confirm({ title: (list.length === 1 ? $t('app.web.send_one', 'Send this to {name}?') : $t('app.web.send_many', 'Send {n} photos and videos to {name}?')).replace('{n}', String(list.length)).replace('{name}', to), message: list.length === 1 ? list[0].name : undefined, ok: $t('app.web.send', 'Send') });
    if (ok) { hold(list); go.current(); } else for (const f of list) (globalThis as any).URL?.revokeObjectURL?.(f.uri);
  }) : undefined), [on, to]);
}
