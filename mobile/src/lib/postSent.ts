// A post or story the outbox sent by itself: it is in Home at once and the person is told, whatever page they are on (App.tsx starts this once).
import { useSocial } from '../store/useSocial';
import { t as $t } from './config';
import { flash } from './flash';
import { onSent } from './outbox';
import { waitsForVoice } from './voiceFx';

export function startSentPosts(nav: { navigate: (r: string, p?: any) => void; isReady: () => boolean }) {
  onSent((it, r) => {
    if (!r?.id) return;
    if (it.path === '/sparks') { useSocial.setState((s: any) => ({ sparks: [r, ...s.sparks.filter((x: any) => x.id !== r.id)] })); flash($t('app.lib.postSent.story', 'Your story is live')); return; }
    if (it.path !== '/posts') return;
    if (waitsForVoice(r)) { flash($t('app.screens.Studio.voice_waits', 'Your Drop goes out when its voice effect is ready')); return; }
    useSocial.setState((s: any) => ({ posts: [r, ...s.posts.filter((x: any) => x.id !== r.id)] }));
    flash($t('app.lib.postSent.post', 'Your post is live'), 'ok', () => { if (nav.isReady()) nav.navigate('PostDetail', { id: r.id }); }, $t('app.lib.postSent.see', 'See it'));
  });
}
