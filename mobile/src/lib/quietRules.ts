// The screens nothing may cover (promotions, menus, outside links), and calls in progress. Pure, so it can be tested: every name here
// must be a real screen (test/linkHold.test.ts), because a misspelt one silently protects nothing.
export const SENSITIVE: ReadonlySet<string> = new Set([
  'Call', 'GroupCall', 'LiveCamera', 'DualCamera', 'LiveRoom', 'WatchParty', 'SnapView',                                              // calls, camera, one-time media
  'SignIn', 'Onboarding', 'AccountRecovery', 'GuardianConsent', 'Consents',                                              // sign-in and consent
  'TwoFactor', 'SecurityCenter', 'Devices', 'DeviceCode', 'DeviceApprovals', 'DeleteAccount', 'DeactivateAccount', 'ChangeEmail', 'ChangePassword', 'Passkeys', 'AppPin', 'ChangeHandle', 'AddPhone', 'PhoneAccounts', 'ChatSecurity', 'HushSecurity', 'HushVault', 'ChatBackup', 'SettingsBackup', 'AccountStanding',
  'Stash', 'ProductView', 'BackstagePass', 'Props', 'Payments', 'PaymentResult', 'JoinFee', 'BusinessBilling', 'BoostCreate', 'Payout', 'PayoutDetails', 'RefundRequests']);   // money
/** Pages that keep LoopVib's own colours on a festival day too: money, safety and the account's locks. */
export const PLAIN: ReadonlySet<string> = new Set([...[...SENSITIVE].filter(r => !['Call', 'GroupCall', 'LiveCamera', 'DualCamera', 'LiveRoom', 'WatchParty', 'SnapView', 'SignIn', 'Onboarding'].includes(r)),
  'Wallet', 'MyWallet', 'BillSend', 'MyBills', 'MyReceipt', 'MyReceipts', 'Purchases', 'Payouts', 'Earnings', 'ShopCheckout', 'ShopBill', 'BusinessPlans', 'CreatorPlan', 'MyPlans', 'StorePlans', 'Safety', 'SafetyCentre', 'SafetyNumber', 'DriverSafety',
  'Subscription', 'Memberships', 'RjiPlans', 'Emergency', 'EmergencyCard', 'HelpNow', 'Security', 'MoneySetup', 'MyMoney', 'MoneyBook', 'MoneyPeople']);
/** Coming back from paying on one of these must show the payment's status at once. */
export const PAYING: ReadonlySet<string> = new Set(['Stash', 'ProductView', 'BackstagePass', 'Props', 'Payments', 'PaymentResult', 'JoinFee', 'BusinessBilling']);
/** Calls in progress, counted: a call still counts when another screen is opened over it. */
export function callCounter() {
  const live = new Set<symbol>(); const told = new Set<() => void>();
  return { active: () => live.size > 0, hold: () => { const k = Symbol(); live.add(k); return () => { if (live.delete(k) && !live.size) told.forEach(f => f()); }; },
    /** Runs when the last one has ended. */ over: (f: () => void) => { told.add(f); } };
}
