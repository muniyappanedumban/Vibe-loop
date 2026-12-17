// "Boost this" is offered only when the server sells boosts to this person right now (R151: no button that answers "not available").
import { usePayShown } from './payShown';
import { useEffect, useState } from 'react';
import { call, online } from './api';
import { scope, same } from './accountScope';
export function useBoostOn(open: boolean): boolean {
  const [on, setOn] = useState(false), shown = usePayShown('ad_topup');
  useEffect(() => {
    if (!open || !shown || !online()) return; let alive = true; const mine = scope(); setOn(false);
    call<any>('GET', '/boosts/quote?budget=10000').then(q => { if (alive && same(mine)) setOn(q?.enabled === true); }).catch(() => {});
    return () => { alive = false; };
  }, [open, shown]);
  return on && shown;
}
