// Family Scam Shield (features.familyShield, OFF): the check runs here, on the phone. The words never leave it; only the KIND can, and only when the person taps "Tell".
// Rules, not a model: short patterns of scams common in India, in English, Hindi and Hindi/Tamil/Telugu in English letters. Pure, so it can be tested.
export type ScamKind = 'police' | 'otp' | 'kyc' | 'payment' | 'link' | 'other';
export type ScamRules = { otp?: boolean; links?: boolean; words?: string[] };
const ASK = '(?:send|share|tell|give|forward|read out|bhejo|bhej do|batao|bata do|dedo|de do|sollunga|anuppunga|cheppandi|pampandi)';
const POLICE = /digital arrest|डिजिटल अरेस्ट|\b(?:cbi|ncb|trai|customs|cyber ?crime|narcotics|enforcement directorate|crime branch|police|supreme court)\b[\s\S]{0,120}\b(?:arrest\w*|warrant|video call|money laundering|parcel|seized|used in (?:a )?crime|case (?:is )?(?:filed|registered)|giraftar\w*)\b|गिरफ़?्तार[\s\S]{0,60}(?:वीडियो|कॉल|वारंट)/i;
const OTP = new RegExp(`\\b${ASK}\\b[\\s\\S]{0,40}\\b(?:otp|one[- ]time password|verification code|cvv|upi pin|atm pin)\\b|\\b(?:otp|verification code|cvv|upi pin|atm pin)\\b[\\s\\S]{0,30}\\b${ASK}\\b|\\u0913\\u091f\\u0940\\u092a\\u0940[\\s\\S]{0,30}(?:\\u092d\\u0947\\u091c|\\u092c\\u0924\\u093e|\\u0926\\u0947)`, 'i');
const NEVER = /\b(?:do not|don'?t|never|mat|kisi ko)\b[\s\S]{0,25}\b(?:share|send|tell|batao|bhejo|dena)\b/i;      // a real bank's "never share your OTP"
const KYC = /\bkyc\b[\s\S]{0,60}\b(?:expir\w*|pending|block\w*|suspend\w*|update|complete|verify)\b|\b(?:account|sim|card|aadhaar|pan)\b[\s\S]{0,30}\b(?:will be|is|ho jayega|ho jaega)\b[\s\S]{0,12}\b(?:blocked|suspended|closed|deactivated|band)\b/i;
const PAY = /\b(?:pay|send|deposit|transfer)\b[\s\S]{0,40}\b(?:processing|registration|release|customs|clearance|refund|security|verification) (?:fee|charges?|deposit|amount)\b|\b(?:won|winner|lottery|lucky draw|kbc)\b[\s\S]{0,80}\b(?:lakh|crore|prize|claim|fee)\b/i;
const LINK = /https?:\/\/(?:(?:\d{1,3}\.){3}\d{1,3}|[^/\s]*xn--)|\bhttps?:\/\/\S+\.(?:apk|exe|scr)\b|https?:\/\/\S*(?:kyc|refund|prize|lottery|lucky-?draw|verify-?account|free-?recharge|claim-?now)\S*|https?:\/\/(?:bit\.ly|tinyurl\.com|cutt\.ly|rb\.gy|is\.gd|shorturl\.at)\/\S*[\s\S]{0,120}\b(?:pay|upi|bank|kyc|refund|prize)\b/i;

export function scamKind(text: string | null | undefined, r: ScamRules = {}): ScamKind | null {
  const t = (text ?? '').slice(0, 4000).replace(/[​-‍﻿]/g, '').replace(/[ \t]+/g, ' '); if (t.trim().length < 8) return null;
  if (POLICE.test(t)) return 'police';
  if (r.otp !== false && OTP.test(t) && !NEVER.test(t)) return 'otp';
  if (KYC.test(t)) return 'kyc';
  if (PAY.test(t)) return 'payment';
  if (r.links !== false && LINK.test(t)) return 'link';
  const low = t.toLowerCase(); return (r.words ?? []).some(w => w.length >= 3 && low.includes(w.toLowerCase())) ? 'other' : null;
}
