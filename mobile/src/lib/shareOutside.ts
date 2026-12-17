import { Share } from 'react-native';
import { call, online } from './api';
import { t as $t } from './config';
import { confirm } from './dialog';
import { postLink } from './links';

/** Share sheet: send in Hush (Post2Chat) or share a link outside the app. */
export async function shareOutside(post: { id: string; text: string }) {
  const url = postLink(post.id);
  // a followers-only post: the link opens for nobody else, so the person is told before sending it (GET /posts/{id}/link-check)
  if (online()) {
    const seen = await call<{ open: boolean }>('GET', `/posts/${post.id}/link-check`).catch(() => null);
    if (seen && !seen.open && !await confirm({ title: $t('app.screens.Micro.link_closed', 'Not everyone can open this link'), message: $t('app.screens.Micro.link_closed_why', 'This post is not open to everyone. People who can’t see it in LoopVib will get a page that says so.'), ok: $t('app.screens.Micro.link_anyway', 'Share anyway'), cancel: $t('app.screens.Micro.link_cancel', 'Cancel') })) return;
  }
  await Share.share({ message: `${post.text.slice(0, 80)} — ${url}` }).catch(() => {});
  if (online()) call('POST', `/posts/${post.id}/share`, { to: 'external' }).catch(() => {});
}
