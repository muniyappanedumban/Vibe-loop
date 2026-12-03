import { call, useSession } from './api';
import { arrived, retryId } from './retryId';
/** A new post. Pressed again after a lost answer, or after a later step failed (`then`), it is the same post and not a second one.
 *  `what` names it when the upload gets a new address at every try. */
export async function postOnce(body: Record<string, any>, what = JSON.stringify(body), then?: (p: any) => Promise<unknown>): Promise<any> {
  const key = `post:${useSession.getState().activeId}:${what}`;
  const p = await call<any>('POST', '/posts', { ...body, id: retryId(key) }); if (then) await then(p);
  arrived(key); return p;
}
