// The one place that reports boosted posts as seen. The server sends tokens only while features.boostSeen is ON; without one nothing happens here.
import { AppState } from 'react-native';
import { call, online } from './api';
import { onLeave } from './accountScope';
import { useRoute } from './guard';
import { uid } from './util';
import { makeBoostSeen } from './boostRules';
const b = makeBoostSeen({ now: Date.now, later: (f, ms) => setTimeout(f, ms), cancel: t => clearTimeout(t), newId: () => uid('bs'),
  page: () => useRoute.getState().name ?? '', clear: () => AppState.currentState === 'active' && !useRoute.getState().overlay,
  send: events => (online() ? call('POST', '/boosts/seen', { events }) : Promise.reject(new Error('offline'))) });
export const rememberBoosts = b.remember, dropBoosts = b.drop, forgetBoosts = b.forget, boostStart = b.start, boostEnd = b.end;
AppState.addEventListener('change', b.check); useRoute.subscribe(b.check);
onLeave(b.leave);
