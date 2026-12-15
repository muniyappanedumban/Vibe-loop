export type MoneyTab = 'plan' | 'payments' | 'receipts' | 'access' | 'wallet';
/** The tabs a person sees: access and wallet only while switched on, and always the one they are on (an old link to a switched-off page says so itself). */
export const moneyTabs = (access: boolean, wallet: boolean, here: MoneyTab): MoneyTab[] =>
  (['plan', 'payments', 'receipts', 'access', 'wallet'] as const).filter(t => t === here || (t === 'access' ? access : t === 'wallet' ? wallet : true));
