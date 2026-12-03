// Small decisions of the 1:1 call screen (test/callRules.test.ts).
/** The server tells both people's phones about an answer. 'connect': the caller's phone; 'elsewhere': my other phone answered; 'mine': this phone did. */
export const onAnswer = (isCaller: boolean, state: string, answering: boolean): 'connect' | 'elsewhere' | 'mine' => (isCaller ? 'connect' : state === 'incoming' && !answering ? 'elsewhere' : 'mine');
/** The server said no: 'theirs' = they are calling me right now; 'over' = there is no call, hang up here too; 'show' = only say it. */
export const refused = (ref: string, code: string): 'theirs' | 'over' | 'show' => (ref === 'call.invite' ? (code === 'calling_you' ? 'theirs' : 'over') : ref === 'call.answer' ? 'over' : 'show');
/** Left without hanging up: the other side has to hear it. */
export const mustHangUp = (state: string) => ['calling', 'ringing', 'connected', 'reconnecting'].includes(state);
/** The call this phone is in. A second caller must not take over its screen: that call rings out and shows as missed. */
let now: string | null = null;
export const takeCall = (id: string) => { now = id; return () => { if (now === id) now = null; }; };
export const inOneCall = () => now !== null;
/** An offer while mine is still open (both came back at the same moment, or my offer was lost): one side's counts, and the other starts afresh. */
export const onOffer = (signaling: string, iGoFirst: boolean): 'take' | 'mine' | 'fresh' => (signaling !== 'have-local-offer' ? 'take' : iGoFirst ? 'mine' : 'fresh');
