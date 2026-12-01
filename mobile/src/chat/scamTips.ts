// Scam education (curated #088): explainable tips under incoming messages that ask for the things scammers ask for.
// Runs on this device only (works for end-to-end encrypted chats too); never blocks or reports anything by itself and
// never says a person IS a scammer — it explains the warning sign and what VibeLoop/banks never ask for.
export type ScamTip = { id: string; tip: string };
const RULES: { id: string; re: RegExp; tip: string }[] = [
  { id: 'otp', re: /\b(otp|one[- ]time (pass(word|code)|code)|verification code|6[- ]digit code)\b/i, tip: 'Never share an OTP or verification code — not with friends, “support” or “bank staff”. Anyone asking for it can take over your account or money.' },
  { id: 'upi', re: /\b(upi ?pin|mpin|enter (your )?pin to (receive|get)|scan (this|the) qr to (receive|get))\b/i, tip: 'You never need a UPI PIN or a QR scan to RECEIVE money. A PIN is only for sending.' },
  { id: 'kyc', re: /\b(kyc|pan|aadhaa?r).{0,30}\b(expir|block|suspend|update|verify)/i, tip: 'Banks and VibeLoop don’t ask you to “update KYC” through a chat link. Use the bank’s official app instead.' },
  { id: 'prize', re: /\b(you (have )?won|lottery|lucky draw|prize money|jackpot|kbc)\b/i, tip: 'Real prizes never ask you to pay a fee or tax first to release them.' },
  { id: 'fee', re: /\b(pay|transfer|send)\b.{0,40}\b(processing|registration|release|clearance|customs|security)\s*(fee|charge|deposit)\b/i, tip: 'Being asked to pay a fee to receive a job, loan, prize or parcel is a common scam sign.' },
  { id: 'remote', re: /\b(anydesk|teamviewer|quick ?support|screen ?share)\b/i, tip: 'Don’t install screen-sharing apps for someone you met online — they can see your OTPs and banking apps.' },
  { id: 'job', re: /\b(work from home|part[- ]time job|like (and|&) earn|task.{0,10}earn|daily earn(ing)?s? of)\b/i, tip: '“Easy money for likes or tasks” offers often turn into asking you to deposit money first.' },
];
/** First matching tip for a message, or null. */
export function scamTip(text: string | undefined | null): ScamTip | null {
  if (!text || text.length < 6) return null;
  const r = RULES.find(x => x.re.test(text)); return r ? { id: r.id, tip: r.tip } : null;
}
