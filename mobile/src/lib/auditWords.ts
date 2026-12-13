// The account's own action list showed the server's code names ("auth.otp_login"). These are the words for the common ones; any other name is
// turned into plain text from its last part, so a new server name never shows as code.
const WORDS: Record<string, string> = {
  'auth.otp_login': 'Signed in with a code', 'auth.login': 'Signed in', 'auth.otp_verified': 'Code confirmed', 'auth.device_code': 'Signed in from another device',
  'e2ee.key_replaced': 'Encryption key changed on a device', 'media.download': 'Saved a photo or video', 'order.create': 'Started an order', 'order.paid': 'Paid for an order',
  'refund.request': 'Asked for a refund', 'loop.invite': 'Made a Loop invite', 'hush.export': 'Exported a chat',
};
export const auditWords = (action: string): string => {
  if (WORDS[action]) return WORDS[action];
  if (!/^[a-z0-9][a-z0-9._]*$/.test(action) || !/[._]/.test(action) || action.endsWith('.')) return action;      // already words
  const s = action.split('.').slice(1).join(' ').replace(/_/g, ' ') || action.replace(/_/g, ' '); return s.charAt(0).toUpperCase() + s.slice(1);
};
