"""R160: screens that no layer may switch off: signing in, account, security, privacy, safety reports, the person's data,
deletion, appeals, guardians, own locks (app PIN, passkeys, password), Hush blocking and privacy, emergency info, and money already owed, paid or held. Switching them off would take away what the law or the
person's own safety needs. Kept equal to admin/src/appScreens.ts ESSENTIAL_SCREENS (tests/test_screen_rules.py)."""
ESSENTIAL = frozenset({'JoinFee', 'ShopOrders', 'ShopOrder', 'ShopProblem', 'ShopBill', 'ShopRepeats', 'Account', 'AccountActivity', 'AccountStanding', 'Accounts', 'AdPreferences', 'AppPin', 'BackstagePass', 'BusinessBilling', 'CashFlow', 'ChangePassword', 'ChatSecurity', 'Copyright', 'CopyrightReport', 'DeleteAccount', 'Devices', 'Earnings', 'EmergencyInfo', 'FollowList', 'GuardianConsent', 'HeldComments', 'MyWork', 'HushBlocked', 'HushPrivacy', 'MeSections', 'MutedAndBlocked', 'MyData', 'MyReceipts', 'Nominee', 'Onboarding', 'Passkeys', 'PaymentResult', 'Payments', 'PayoutDetails', 'Payouts', 'Privacy', 'PrivacyDashboard', 'Props', 'Security', 'Settings', 'SettingsHub', 'SignIn', 'SpeakUp', 'SupportTickets', 'TwoFactor', 'Wallet', 'Wellbeing', 'AccountHub', 'AccountRecovery', 'AddPhone', 'AskRemoval', 'Balance', 'ChangeEmail', 'ChatMain', 'Consents', 'ContactSupport', 'DataUse', 'DeactivateAccount', 'DeviceApprovals', 'DeviceCode', 'Emergency', 'FamilyAlert', 'IdCheck', 'Main', 'MeSection', 'Memberships', 'MyReceipt', 'PhoneAccounts', 'PrivacyCheckup', 'PrivateUnlock', 'Purchases', 'QrPairApprove', 'RefundRequests', 'RemovalRequests', 'SafeCircle', 'SafetyCentre', 'SafetyNumber', 'ServiceStatus', 'ShopCase', 'ShopCases', 'Subscription', 'SupportTicket'})


def validate(override: dict) -> str | None:
    s = override.get("screens")
    if not isinstance(s, dict): return None
    bad = sorted(k for k, v in s.items() if v is False and k in ESSENTIAL)
    return f"These screens can't be switched off (account, safety, law or money owed): {', '.join(bad)}" if bad else None


def keep(screens: dict) -> dict:
    """An older saved layer that switched one off: it stays on."""
    return {**screens, **{k: True for k in ESSENTIAL if screens.get(k) is False}}
