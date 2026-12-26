// The compact look for the money screens (wallet, payments, transactions, orders; owner 19 Dec night). Read only when features.lookCompact is on;
// OFF returns nothing, so the screens look as today. Values come from theme/tokens LOOK (vibeloop7), never typed again here.
import { useFeature } from './config';
import { C, LOOK } from '../theme/tokens';

/** The colours are read while drawing: a constant made at the start kept the light ones, and the balance stood white on white in dark mode (26 Dec). */
export const lookCard = () => ({ padding: LOOK.cardPad, borderRadius: LOOK.cardRadius, borderWidth: LOOK.border, borderColor: C.line, shadowOpacity: LOOK.shadowOpacity, marginBottom: LOOK.rowGap });
/** Flat total card instead of the coloured one: the ground of every card (white in light mode), thin border. */
export const lookTotal = () => ({ ...lookCard(), backgroundColor: C.surface });
/** null when the switch is off. */
export function useMoneyLook() { const on = useFeature('lookCompact'); return on ? { card: lookCard(), total: lookTotal(), gap: LOOK.rowGap } : null; }
