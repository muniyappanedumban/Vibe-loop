// An invite shared outside the app: an ordinary web address, because other apps don't make loopvib:// links tappable. The page has one button that
// opens the app (server: public_site.invite). Pasting it in the app works too (QrJoin reads the code at its end).
import { useSession } from './api';
import { t as $t } from './config';
export const inviteUrl = (token: string): string => `${useSession.getState().apiUrl.replace(/\/+$/, '')}/_site/qr/${token}`;
export const inviteMessage = (token: string): string => $t('app.lib.inviteLink.message', 'Join my room on LoopVib: {link}').replace('{link}', inviteUrl(token));
